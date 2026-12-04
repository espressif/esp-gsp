# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

include_guard(GLOBAL)
include("${CMAKE_CURRENT_LIST_DIR}/gsp_compatibility_contract.cmake")

function(_esp_gsp_json_get output json)
    string(JSON value ERROR_VARIABLE json_error GET "${json}" ${ARGN})
    if(json_error)
        string(JOIN "." json_path ${ARGN})
        message(FATAL_ERROR
            "esp-gsp: invalid GSPC compatibility response at ${json_path}: "
            "${json_error}")
    endif()
    set(${output} "${value}" PARENT_SCOPE)
endfunction()

function(_esp_gsp_require_equal label actual expected)
    if(NOT "${actual}" STREQUAL "${expected}")
        message(FATAL_ERROR
            "esp-gsp: incompatible GSPC ${label}: compiler=${actual}, "
            "component=${expected}. Select the recommended GSPC release or "
            "update the ESP-GSP component.")
    endif()
endfunction()

function(esp_gsp_validate_gspc_compatibility compatibility_json)
    # Optional authoring tooling must not make an otherwise compatible older
    # compiler unusable. Callers only advertise sidecars this tool can emit.
    string(JSON context_schema ERROR_VARIABLE context_error GET
        "${compatibility_json}" compiler_features compile_context)
    if(context_error)
        set(context_schema 0)
    endif()
    set_property(GLOBAL PROPERTY ESP_GSPC_CONTEXT_SCHEMA "${context_schema}")
    string(JSON feature_report ERROR_VARIABLE feature_report_error GET
        "${compatibility_json}" compiler_features link_feature_report)
    if(feature_report_error)
        set(feature_report 0)
    endif()
    set_property(GLOBAL PROPERTY ESP_GSPC_FEATURE_REPORT "${feature_report}")
    string(JSON animation_deflate ERROR_VARIABLE animation_deflate_error GET
        "${compatibility_json}" compiler_features animation_deflate)
    if(animation_deflate_error)
        set(animation_deflate 0)
    endif()
    set_property(GLOBAL PROPERTY ESP_GSPC_ANIMATION_DEFLATE "${animation_deflate}")
    string(JSON font_a8_rle ERROR_VARIABLE font_a8_rle_error GET
        "${compatibility_json}" compiler_features font_a8_rle)
    if(font_a8_rle_error)
        set(font_a8_rle 0)
    endif()
    set_property(GLOBAL PROPERTY ESP_GSPC_FONT_A8_RLE "${font_a8_rle}")
    string(JSON bundle_byte_budget ERROR_VARIABLE bundle_byte_budget_error GET
        "${compatibility_json}" compiler_features bundle_byte_budget)
    if(bundle_byte_budget_error)
        set(bundle_byte_budget 0)
    endif()
    set_property(GLOBAL PROPERTY ESP_GSPC_BUNDLE_BYTE_BUDGET "${bundle_byte_budget}")
    string(JSON cli_resource_overrides ERROR_VARIABLE cli_resource_overrides_error GET
        "${compatibility_json}" compiler_features cli_resource_overrides)
    if(cli_resource_overrides_error)
        set(cli_resource_overrides 0)
    endif()
    set_property(GLOBAL PROPERTY ESP_GSPC_CLI_RESOURCE_OVERRIDES "${cli_resource_overrides}")
    foreach(feature IN ITEMS localization media_options)
        string(JSON feature_version ERROR_VARIABLE feature_error GET
            "${compatibility_json}" compiler_features "${feature}")
        if(feature_error)
            set(feature_version 0)
        endif()
        string(TOUPPER "${feature}" feature_upper)
        set_property(GLOBAL PROPERTY "ESP_GSPC_${feature_upper}" "${feature_version}")
    endforeach()
    # Functions are global, but the first includer's directory variables are
    # not. Load the generated values in this call's scope as well.
    include("${CMAKE_CURRENT_FUNCTION_LIST_DIR}/gsp_compatibility_contract.cmake")
    _esp_gsp_json_get(contract_schema "${compatibility_json}"
        schema_version)
    _esp_gsp_require_equal("contract schema" "${contract_schema}"
        "${ESP_GSP_COMPATIBILITY_SCHEMA_VERSION}")

    foreach(format_name IN LISTS ESP_GSP_COMPATIBILITY_FORMATS)
        string(TOUPPER "${format_name}" format_upper)
        _esp_gsp_json_get(actual_major "${compatibility_json}"
            formats "${format_name}" major)
        _esp_gsp_json_get(actual_minor "${compatibility_json}"
            formats "${format_name}" minor)
        _esp_gsp_require_equal("${format_upper} major" "${actual_major}"
            "${ESP_GSP_COMPATIBILITY_${format_upper}_MAJOR}")
        _esp_gsp_require_equal("${format_upper} minor" "${actual_minor}"
            "${ESP_GSP_COMPATIBILITY_${format_upper}_MINOR}")
    endforeach()

    foreach(part IN ITEMS major minor)
        string(TOUPPER "${part}" part_upper)
        _esp_gsp_json_get(actual "${compatibility_json}"
            formats gspb_deployable "${part}")
        _esp_gsp_require_equal("GSPB deployable ${part}" "${actual}"
            "${ESP_GSP_COMPATIBILITY_GSPB_DEPLOYABLE_${part_upper}}")
        _esp_gsp_json_get(actual "${compatibility_json}"
            gmd_runtime_abi "${part}")
        _esp_gsp_require_equal("GMD runtime ABI ${part}" "${actual}"
            "${ESP_GSP_COMPATIBILITY_GMD_RUNTIME_ABI_${part_upper}}")
    endforeach()

    _esp_gsp_json_get(actual "${compatibility_json}" requirements_version)
    _esp_gsp_require_equal("requirements record" "${actual}"
        "${ESP_GSP_COMPATIBILITY_REQUIREMENTS_VERSION}")
    _esp_gsp_json_get(actual "${compatibility_json}" config schema_version)
    _esp_gsp_require_equal("configuration schema" "${actual}"
        "${ESP_GSP_COMPATIBILITY_CONFIG_SCHEMA}")
    _esp_gsp_json_get(actual "${compatibility_json}" config abi_version)
    _esp_gsp_require_equal("configuration ABI" "${actual}"
        "${ESP_GSP_COMPATIBILITY_CONFIG_ABI}")

    # Matching binary formats do not imply support for every compiler option.
    # Only require this feature when the project actually excludes JPEG.
    if(DEFINED CONFIG_ESP_GSP_ENABLE_JPEG AND NOT CONFIG_ESP_GSP_ENABLE_JPEG)
        string(JSON feature_type ERROR_VARIABLE feature_error TYPE
            "${compatibility_json}" compiler_features jpeg_disable_constraint)
        if(NOT feature_error AND feature_type STREQUAL "BOOLEAN")
            string(JSON jpeg_constraint GET
                "${compatibility_json}" compiler_features jpeg_disable_constraint)
        else()
            set(jpeg_constraint OFF)
        endif()
        if(NOT jpeg_constraint)
            message(FATAL_ERROR
                "esp-gsp: CONFIG_ESP_GSP_ENABLE_JPEG=n requires GSPC with "
                "--disable-jpeg support. Update/rebuild GSPC together with "
                "this component, then update the project .gspc_version or "
                "GSPC_EXECUTABLE. Alternatively keep JPEG enabled.")
        endif()
    endif()
endfunction()

function(esp_gsp_check_gspc executable output_version)
    execute_process(
        COMMAND "${executable}" compatibility
        RESULT_VARIABLE compatibility_result
        OUTPUT_VARIABLE compatibility_json
        ERROR_VARIABLE compatibility_error
        OUTPUT_STRIP_TRAILING_WHITESPACE)
    if(NOT compatibility_result EQUAL 0)
        message(FATAL_ERROR
            "esp-gsp: ${executable} does not provide a compatible machine-"
            "readable contract: ${compatibility_error}")
    endif()
    esp_gsp_validate_gspc_compatibility("${compatibility_json}")
    _esp_gsp_json_get(gspc_version "${compatibility_json}" gspc_version)
    set(${output_version} "gspc ${gspc_version}" PARENT_SCOPE)
endfunction()

function(esp_gsp_check_gspc_command output_version)
    execute_process(
        COMMAND ${ARGN} compatibility
        RESULT_VARIABLE compatibility_result
        OUTPUT_VARIABLE compatibility_json
        ERROR_VARIABLE compatibility_error
        OUTPUT_STRIP_TRAILING_WHITESPACE
        ERROR_STRIP_TRAILING_WHITESPACE)
    if(NOT compatibility_result EQUAL 0)
        string(REPLACE ";" " " command_text "${ARGN}")
        message(FATAL_ERROR
            "esp-gsp: ${command_text} does not provide a compatible machine-"
            "readable contract: ${compatibility_error}")
    endif()
    esp_gsp_validate_gspc_compatibility("${compatibility_json}")
    _esp_gsp_json_get(gspc_version "${compatibility_json}" gspc_version)
    set(${output_version} "gspc ${gspc_version}" PARENT_SCOPE)
endfunction()
