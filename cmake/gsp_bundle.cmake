# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
#
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
include("${CMAKE_CURRENT_LIST_DIR}/gsp_context.cmake")
include("${CMAKE_CURRENT_LIST_DIR}/gsp_generated.cmake")
include("${CMAKE_CURRENT_LIST_DIR}/gsp_features.cmake")

# gsp_add_bundle(<component_lib>
#                [SCENES <scene0.json> [scene1.json ...]]
#                [PIXEL_FORMAT rgb565|rgb888]
#                [IMAGE_CACHE_BYTES <bytes>]
#                [BUNDLE_MAX_BYTES <bytes>]
#                [STATIC_BAKE_MAX_BYTES <bytes>]
#                [FONT_CODEC a8|a8_rle]
#                [DYNAMIC_FONT <font.ttf>]
#                [PROFILE <expert-override.yaml>]
#                [COMPONENTS_DIR <directory>]
#                [I18N <catalog.json|dir> LOCALE <code_str>
#                 [FALLBACK_LOCALE <code_str>] [I18N_STRICT]]
#                [IMAGE_PNG] [IMAGE_PNG8] [IMAGE_ALPHA_TRIM] [DEFLATE_ZOPFLI] [ANIMATION_EAF4]
#                [DEPLOYABLE]
#                [SYMBOL <name>])
#
# With no SCENES argument, JSON files are discovered in the project-level
# scenes/ directory. Explicit SCENES paths are the advanced mode for projects
# that keep JSON in multiple locations.
#
# Compiles the scene JSONs with gspc at BUILD time (scene ids by
# position), packs one .gspb, embeds it as <SYMBOL>_start/_end
# (default: bundle_start/bundle_end, 64-byte aligned rodata) and adds
# one <SYMBOL>_gsp.h application header plus the per-scene advanced
# headers (binds/actions/objects/templates) to the component's include
# path. Scene edits rebuild automatically; no committed artifacts, no
# manual regenerate step.
# DEPLOYABLE additionally stores self-describing runtime metadata in
# the GSPB. The generated-header path remains available and is the default.
#
# Advanced applications that provide TTF/OTF data at runtime can call
# gsp_enable_freetype() directly instead of using DYNAMIC_FONT.
function(gsp_enable_freetype)
    get_filename_component(gsp_root
        "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/.." ABSOLUTE)
    get_property(gsp_lib GLOBAL PROPERTY ESP_GSP_COMPONENT_LIB)
    if(NOT gsp_lib OR NOT TARGET ${gsp_lib})
        message(FATAL_ERROR
            "gsp_enable_freetype: esp-gsp component target is unavailable")
    endif()
    idf_build_get_property(build_components BUILD_COMPONENTS)
    get_target_property(gsp_freetype_enabled
        ${gsp_lib} ESP_GSP_FREETYPE_ENABLED)
    # A weak runtime reference leaves this member out of AOT consumer links.
    # Explicit enablement roots it, including when building release archives.
    target_link_libraries(${gsp_lib} INTERFACE "-Wl,-u,esp_gsp_freetype_provider")
    if(gsp_freetype_enabled)
        return()
    endif()

    set(freetype_component "")
    foreach(candidate IN ITEMS espressif__freetype freetype)
        if(candidate IN_LIST build_components)
            set(freetype_component "${candidate}")
            break()
        endif()
    endforeach()
    if(NOT freetype_component)
        message(FATAL_ERROR
            "gsp_enable_freetype: managed component espressif/freetype "
            "is unavailable; check esp-gsp's idf_component.yml dependencies")
    endif()
    idf_component_get_property(freetype_lib
        ${freetype_component} COMPONENT_LIB)
    get_target_property(gsp_is_prebuilt ${gsp_lib} ESP_GSP_PREBUILT)
    if(gsp_is_prebuilt)
        # Release archives are compiled with FreeType support already. Keep the
        # dependency explicit but never try to add excluded implementation
        # source to a source-free managed component.
        target_link_libraries(${gsp_lib} PRIVATE ${freetype_lib})
        set_property(TARGET ${gsp_lib}
            PROPERTY ESP_GSP_FREETYPE_ENABLED TRUE)
        message(STATUS "esp-gsp: FreeType enabled in prebuilt library")
        return()
    endif()
    target_sources(${gsp_lib} PRIVATE
        "${gsp_root}/src/runtime/gsp_freetype.c"
        "${gsp_root}/src/ui/esp_gsp_freetype.c")
    target_compile_definitions(${gsp_lib} PRIVATE GSP_ENABLE_FREETYPE=1)
    target_link_libraries(${gsp_lib} PRIVATE ${freetype_lib})
    set_property(TARGET ${gsp_lib}
        PROPERTY ESP_GSP_FREETYPE_ENABLED TRUE)
    message(STATUS "esp-gsp: FreeType enabled by application")
endfunction()

# Memory-mapped PSRAM alone cannot serve heap_caps allocations. Keep
# explicit PROFILE overrides and SDKs without the MEMMAP choice unchanged.
function(_esp_gsp_profile_psram out_var explicit_profile)
    if(CONFIG_SPIRAM AND (NOT CONFIG_SPIRAM_USE_MEMMAP OR explicit_profile))
        set(${out_var} ON PARENT_SCOPE)
    else()
        set(${out_var} OFF PARENT_SCOPE)
    endif()
endfunction()

function(_esp_gsp_jpeg_enabled out_var)
    if(DEFINED CONFIG_ESP_GSP_ENABLE_JPEG AND NOT CONFIG_ESP_GSP_ENABLE_JPEG)
        set(${out_var} OFF PARENT_SCOPE)
    else()
        set(${out_var} ON PARENT_SCOPE)
    endif()
endfunction()

# Align compiler capabilities with the firmware link setting for both derived
# and explicit profiles. Keep this idempotent because assets can inherit the
# argument list from gsp_add_bundle().
function(_esp_gsp_apply_jpeg_disable_constraint out_var)
    set(args "${${out_var}}")
    _esp_gsp_jpeg_enabled(jpeg_enabled)
    if(NOT jpeg_enabled AND NOT "--disable-jpeg" IN_LIST args)
        list(APPEND args --disable-jpeg)
    endif()
    set(${out_var} "${args}" PARENT_SCOPE)
endfunction()

function(_esp_gsp_apply_animation_deflate_constraint out_var)
    set(args "${${out_var}}")
    list(REMOVE_ITEM args --animation-deflate --disable-animation-deflate)
    get_property(supported GLOBAL PROPERTY ESP_GSPC_ANIMATION_DEFLATE)
    if(CONFIG_ESP_GSP_ENABLE_ANIM_DEFLATE)
        if(NOT supported STREQUAL "1")
            message(FATAL_ERROR "esp-gsp: animation DEFLATE requires a matching GSPC with animation_deflate support")
        endif()
        list(APPEND args --animation-deflate)
    elseif(supported STREQUAL "1")
        list(APPEND args --disable-animation-deflate)
    endif()
    set(${out_var} "${args}" PARENT_SCOPE)
endfunction()

# CONFIG_ESP_GSP_ENABLE_JPEG=n removes the decoder from the firmware, so the
# derived target profile must stop advertising JPEG. gspc keeps the other
# encoding choices and reports GSPC-RS-CAPABILITY for explicitly authored JPEG.
function(_esp_gsp_jpeg_profile_args out_var decoded_cache_available)
    set(jpeg_profile_args "")
    _esp_gsp_jpeg_enabled(jpeg_enabled)
    if(NOT jpeg_enabled)
        set(decoded_cache_available FALSE)
    endif()
    if(decoded_cache_available)
        if(CONFIG_SOC_JPEG_CODEC_SUPPORTED)
            list(APPEND jpeg_profile_args --hardware-jpeg)
        endif()
        if(TARGET idf::espressif__esp_new_jpeg OR
                TARGET idf::esp_new_jpeg)
            list(APPEND jpeg_profile_args --software-jpeg)
        endif()
    endif()
    set(${out_var} "${jpeg_profile_args}" PARENT_SCOPE)
endfunction()

function(gsp_add_bundle target)
    get_property(runtime_finalized GLOBAL PROPERTY ESP_GSP_RUNTIME_FINALIZED)
    if(runtime_finalized)
        message(FATAL_ERROR "gsp_add_bundle: register bundles before the deferred runtime specialization step")
    endif()
    cmake_parse_arguments(
        ARG "DEPLOYABLE;I18N_STRICT;IMAGE_PNG;IMAGE_PNG8;IMAGE_ALPHA_TRIM;DEFLATE_ZOPFLI;ANIMATION_EAF4"
        "PROFILE;SYMBOL;PIXEL_FORMAT;IMAGE_CACHE_BYTES;BUNDLE_MAX_BYTES;STATIC_BAKE_MAX_BYTES;FONT_CODEC;DYNAMIC_FONT;COMPONENTS_DIR;I18N;LOCALE;FALLBACK_LOCALE"
        "SCENES" ${ARGN})
    if(ARG_UNPARSED_ARGUMENTS)
        message(FATAL_ERROR "gsp_add_bundle: unknown arguments: ${ARG_UNPARSED_ARGUMENTS}")
    endif()
    foreach(gsp_missing_kw IN ITEMS COMPONENTS_DIR FONT_CODEC BUNDLE_MAX_BYTES STATIC_BAKE_MAX_BYTES I18N LOCALE FALLBACK_LOCALE)
        if("${gsp_missing_kw}" IN_LIST ARG_KEYWORDS_MISSING_VALUES)
            message(FATAL_ERROR "gsp_add_bundle: missing values for: ${gsp_missing_kw}")
        endif()
    endforeach()
    esp_gsp_component_inputs(component_args component_deps "${ARG_COMPONENTS_DIR}")
    if(NOT ARG_SCENES)
        set(gsp_default_scene_dir "${PROJECT_DIR}/scenes")
        esp_gsp_glob_literal(scene_dir_pattern "${gsp_default_scene_dir}")
        file(GLOB ARG_SCENES CONFIGURE_DEPENDS LIST_DIRECTORIES FALSE "${scene_dir_pattern}/*.json")
        list(SORT ARG_SCENES)
        if(NOT ARG_SCENES)
            message(FATAL_ERROR
                "gsp_add_bundle: no JSON scenes found in "
                "${gsp_default_scene_dir}; create project/scenes/*.json or "
                "pass SCENES with explicit paths")
        endif()
        message(STATUS
            "gsp_add_bundle: using project scenes directory "
            "${gsp_default_scene_dir}")
    endif()
    if(NOT ARG_SYMBOL)
        set(ARG_SYMBOL bundle)
    endif()
    if(NOT ARG_SYMBOL MATCHES "^[A-Za-z_][A-Za-z0-9_]*$")
        message(FATAL_ERROR
            "gsp_add_bundle: SYMBOL must be a C identifier: ${ARG_SYMBOL}")
    endif()

    get_filename_component(gsp_root
        "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/.." ABSOLUTE)
    include("${gsp_root}/cmake/gsp_example_assets.cmake")
    gsp_example_assets_prepare("${gsp_root}" gsp_example_assets_target)
    include("${gsp_root}/cmake/gsp_build_caps.cmake")
    include("${gsp_root}/cmake/gsp_compatibility.cmake")
    include("${gsp_root}/cmake/gsp_toolchain.cmake")
    get_property(gspc_command GLOBAL PROPERTY ESP_GSPC_COMMAND)
    if(NOT gspc_command)
        esp_gsp_resolve_gspc("${gsp_root}" gspc_command gspc_dependencies
            gspc_source)
        message(STATUS "esp-gsp: compiler ${gspc_command} (${gspc_source}); component ${gsp_root}")
        esp_gsp_check_gspc_command(gspc_version ${gspc_command})
        set_property(GLOBAL PROPERTY ESP_GSPC_COMMAND
            "${gspc_command}")
        set_property(GLOBAL PROPERTY ESP_GSPC_DEPENDENCIES
            "${gspc_dependencies}")
        message(STATUS "esp-gsp: using ${gspc_version} from ${gspc_source} "
            "(${gspc_command})")
    else()
        get_property(gspc_dependencies GLOBAL PROPERTY ESP_GSPC_DEPENDENCIES)
    endif()
    set(gen_dir "${CMAKE_CURRENT_BINARY_DIR}/gsp_gen_${ARG_SYMBOL}")
    set(bundle_path "${gen_dir}/${ARG_SYMBOL}.gspb")
    set(bundle_depfile "${gen_dir}/${ARG_SYMBOL}.d")
    set(api_header "${gen_dir}/${ARG_SYMBOL}_gsp.h")
    set(context_outputs "")
    get_property(context_schema GLOBAL PROPERTY ESP_GSPC_CONTEXT_SCHEMA)
    if(context_schema STREQUAL "1")
        set(context_outputs "${gen_dir}/${ARG_SYMBOL}_gsp.context.json")
        esp_gsp_register_context("${context_outputs}")
    endif()
    set(dynamic_font_api_args "")
    set(dynamic_font_deps "")
    set(dynamic_font_embed_s "")
    set(bundle_config_args "")
    set(gspc_source_deps "")
    if(gspc_command STREQUAL "${gsp_root}/ci/gspc-dev")
        esp_gsp_glob_literal(gspc_pattern "${gsp_root}/tools/gspc")
        file(GLOB_RECURSE gspc_source_deps CONFIGURE_DEPENDS
            "${gspc_pattern}/*.rs"
            "${gspc_pattern}/Cargo.toml"
            "${gspc_pattern}/Cargo.lock"
            "${gspc_pattern}/*/Cargo.toml"
            "${gspc_pattern}/*/build.rs")
        list(APPEND gspc_source_deps
            "${gsp_root}/formats/gsp_format.yaml")
    endif()
    # AUTO is a runtime/project value, not a compiler ceiling. gspc must be
    # allowed to derive the exact requirement up to the prebuilt capability.
    set(gsp_list_max_slots "${CONFIG_ESP_GSP_LIST_MAX_SLOTS}")
    if(NOT gsp_list_max_slots)
        set(gsp_list_max_slots
            "${ESP_GSP_CAPACITY_LIMIT_LIST_MAX_SLOTS}")
    endif()
    set(gsp_list_text_slots "${CONFIG_ESP_GSP_LIST_TEXT_SLOTS}")
    if(NOT gsp_list_text_slots)
        set(gsp_list_text_slots
            "${ESP_GSP_CAPACITY_LIMIT_LIST_TEXT_SLOTS}")
    endif()
    set(gsp_instance_states_per_slot
        "${CONFIG_ESP_GSP_INSTANCE_STATES_PER_SLOT}")
    if(NOT gsp_instance_states_per_slot)
        set(gsp_instance_states_per_slot
            "${ESP_GSP_CAPACITY_LIMIT_INSTANCE_STATES_PER_SLOT}")
    endif()
    foreach(gsp_project_var IN ITEMS
            CONFIG_ESP_GSP_MAX_SCENES CONFIG_ESP_GSP_MAX_LISTS
            CONFIG_ESP_GSP_LIST_MAX_SLOTS CONFIG_ESP_GSP_LIST_TEXT_SLOTS
            CONFIG_ESP_GSP_TEXT_SLOTS
            CONFIG_ESP_GSP_DEFAULT_DYNAMIC_IMAGE_SLOTS
            CONFIG_ESP_GSP_CONTEXT_DEFAULT_INSTANCES
            CONFIG_ESP_GSP_CONTEXT_DEFAULT_GLYPH_RUNS
            CONFIG_ESP_GSP_STACK_VIEW_MAX_DEPTH
            CONFIG_ESP_GSP_INSTANCE_STATES_PER_SLOT
            CONFIG_ESP_GSP_MAX_ASSET_ANIMS)
        if(NOT DEFINED ${gsp_project_var} OR "${${gsp_project_var}}" STREQUAL "")
            set(${gsp_project_var} 0)
        endif()
    endforeach()
    foreach(gsp_auto_capacity IN ITEMS
            MAX_SCENES MAX_LISTS TEXT_SLOTS CONTEXT_DEFAULT_INSTANCES
            CONTEXT_DEFAULT_GLYPH_RUNS STACK_VIEW_MAX_DEPTH
            INSTANCE_STATES_PER_SLOT MAX_ASSET_ANIMS)
        set(gsp_project_${gsp_auto_capacity}
            "${CONFIG_ESP_GSP_${gsp_auto_capacity}}")
        if(NOT gsp_project_${gsp_auto_capacity})
            set(gsp_project_${gsp_auto_capacity}
                "${ESP_GSP_CAPACITY_LIMIT_${gsp_auto_capacity}}")
        endif()
    endforeach()
    set(slot_limit_args
        --list-max-slots "${gsp_list_max_slots}"
        --list-text-slots "${gsp_list_text_slots}"
        --instance-states-per-slot
            "${gsp_instance_states_per_slot}"
        --max-dynamic-image-targets
            "${ESP_GSP_BUILD_CAP_MAX_DYNAMIC_IMAGE_TARGETS}"
        --max-font-packs "${ESP_GSP_BUILD_CAP_MAX_FONTS_PER_SCENE}"
        --project-max-scenes "${gsp_project_MAX_SCENES}"
        --project-max-lists "${gsp_project_MAX_LISTS}"
        --project-list-max-slots "${gsp_list_max_slots}"
        --project-list-text-slots "${gsp_list_text_slots}"
        --project-text-slots "${gsp_project_TEXT_SLOTS}"
        --project-dynamic-image-slots
            "${CONFIG_ESP_GSP_DEFAULT_DYNAMIC_IMAGE_SLOTS}"
        --project-component-instances
            "${gsp_project_CONTEXT_DEFAULT_INSTANCES}"
        --project-stack-view-max-depth
            "${gsp_project_STACK_VIEW_MAX_DEPTH}"
        --project-instance-states-per-slot
            "${gsp_project_INSTANCE_STATES_PER_SLOT}"
        --project-glyph-run-slots
            "${gsp_project_CONTEXT_DEFAULT_GLYPH_RUNS}"
        --project-max-asset-anims "${gsp_project_MAX_ASSET_ANIMS}")
    if(DEFINED CONFIG_ESP_GSP_ENABLE_IMAGE_CACHE AND NOT CONFIG_ESP_GSP_ENABLE_IMAGE_CACHE
            AND ARG_IMAGE_CACHE_BYTES)
        message(FATAL_ERROR "gsp_add_bundle: IMAGE_CACHE_BYTES conflicts with CONFIG_ESP_GSP_ENABLE_IMAGE_CACHE=n. Enable decoded-image caching or omit IMAGE_CACHE_BYTES to use region decoding.")
    endif()
    _esp_gsp_profile_psram(profile_psram "${ARG_PROFILE}")
    if((DEFINED CONFIG_ESP_GSP_ENABLE_IMAGE_CACHE AND NOT CONFIG_ESP_GSP_ENABLE_IMAGE_CACHE)
            OR (NOT profile_psram AND NOT ARG_IMAGE_CACHE_BYTES))
        list(APPEND bundle_config_args --default-disable-image-cache)
    endif()
    if(ARG_DYNAMIC_FONT)
        get_filename_component(dynamic_font_abs "${ARG_DYNAMIC_FONT}" ABSOLUTE
            BASE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
        if(NOT EXISTS "${dynamic_font_abs}")
            message(FATAL_ERROR
                "gsp_add_bundle: dynamic font does not exist: "
                "${dynamic_font_abs}")
        endif()
        gsp_enable_freetype()
        set(dynamic_font_symbol "${ARG_SYMBOL}_dynamic_font")
        set(dynamic_font_api_args
            --dynamic-font-symbol "${dynamic_font_symbol}")
        set(dynamic_font_deps "${dynamic_font_abs}")
    endif()

    set(scene_paths "")
    foreach(scene IN LISTS ARG_SCENES)
        get_filename_component(abs "${scene}" ABSOLUTE
            BASE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
        list(APPEND scene_paths "${abs}")
    endforeach()
    esp_gsp_scene_outputs(scene_api_headers scene_api_byproducts
        "${gen_dir}" "${ARG_DEPLOYABLE}" ${scene_paths})

    set(deployable_args "")
    if(ARG_DEPLOYABLE)
        list(APPEND deployable_args --deployable)
    endif()

    set(profile_args "")
    set(profile_deps "")
    if(ARG_PROFILE)
        get_filename_component(profile_abs "${ARG_PROFILE}" ABSOLUTE
            BASE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
        set(profile_args --profile "${profile_abs}")
        set(profile_deps "${profile_abs}")
    else()
        if(NOT ARG_PIXEL_FORMAT)
            set(ARG_PIXEL_FORMAT rgb565)
        endif()
        if(NOT ARG_PIXEL_FORMAT STREQUAL "rgb565" AND
                NOT ARG_PIXEL_FORMAT STREQUAL "rgb888")
            message(FATAL_ERROR
                "gsp_add_bundle: PIXEL_FORMAT must be rgb565 or rgb888")
        endif()
        set(profile_args
            --platform-soc "${IDF_TARGET}"
            --pixel-format "${ARG_PIXEL_FORMAT}")
        if(profile_psram)
            list(APPEND profile_args --psram)
        endif()
        # JPEG/JPEG_A8 always needs a decoded-image cache. Hardware
        # acceleration and the esp_new_jpeg software decoder are advertised
        # independently so explicit JPEG remains usable on software targets
        # without changing the compiler's hardware-only auto-JPEG policy.
        set(decoded_cache_available FALSE)
        if(CONFIG_ESP_GSP_ENABLE_IMAGE_CACHE AND
                (profile_psram OR ARG_IMAGE_CACHE_BYTES))
            set(decoded_cache_available TRUE)
        endif()
        _esp_gsp_jpeg_profile_args(jpeg_profile_args
            "${decoded_cache_available}")
        list(APPEND profile_args ${jpeg_profile_args})
        if(CONFIG_SOC_PPA_SUPPORTED)
            list(APPEND profile_args --ppa)
        endif()
        if(CONFIG_SOC_DMA2D_SUPPORTED)
            list(APPEND profile_args --dma2d)
        endif()
    endif()
    if(DEFINED ARG_IMAGE_CACHE_BYTES AND NOT "${ARG_IMAGE_CACHE_BYTES}" STREQUAL "")
        list(APPEND profile_args --image-cache-bytes "${ARG_IMAGE_CACHE_BYTES}")
    endif()
    _esp_gsp_apply_jpeg_disable_constraint(profile_args)
    _esp_gsp_apply_animation_deflate_constraint(profile_args)

    # Bundle-only resource overrides stay separate from ESP_GSP_ASSET_PROFILE_ARGS
    # because gspc assets compiles media packages rather than scene/font bundles.
    set(bundle_override_args "")
    if(DEFINED ARG_FONT_CODEC AND NOT "${ARG_FONT_CODEC}" STREQUAL "")
        string(TOLOWER "${ARG_FONT_CODEC}" gsp_font_codec)
        if(NOT gsp_font_codec STREQUAL "a8" AND NOT gsp_font_codec STREQUAL "a8_rle")
            message(FATAL_ERROR "gsp_add_bundle: FONT_CODEC must be a8 or a8_rle (got '${ARG_FONT_CODEC}')")
        endif()
        get_property(gsp_cli_overrides GLOBAL PROPERTY ESP_GSPC_CLI_RESOURCE_OVERRIDES)
        get_property(gsp_font_rle GLOBAL PROPERTY ESP_GSPC_FONT_A8_RLE)
        if(NOT gsp_cli_overrides STREQUAL "1" OR (gsp_font_codec STREQUAL "a8_rle" AND NOT gsp_font_rle STREQUAL "1"))
            message(FATAL_ERROR
                "gsp_add_bundle: FONT_CODEC ${gsp_font_codec} requires a matching GSPC with "
                "font_a8_rle and cli_resource_overrides support. Update/rebuild GSPC together with this component.")
        endif()
        list(APPEND bundle_override_args --font-codec "${gsp_font_codec}")
    endif()
    if(DEFINED ARG_BUNDLE_MAX_BYTES AND NOT "${ARG_BUNDLE_MAX_BYTES}" STREQUAL "")
        if(NOT ARG_BUNDLE_MAX_BYTES MATCHES "^[0-9]+$")
            message(FATAL_ERROR "gsp_add_bundle: BUNDLE_MAX_BYTES must be a non-negative integer (got '${ARG_BUNDLE_MAX_BYTES}')")
        endif()
        get_property(gsp_cli_overrides GLOBAL PROPERTY ESP_GSPC_CLI_RESOURCE_OVERRIDES)
        get_property(gsp_bundle_budget GLOBAL PROPERTY ESP_GSPC_BUNDLE_BYTE_BUDGET)
        if(NOT gsp_cli_overrides STREQUAL "1" OR NOT gsp_bundle_budget STREQUAL "1")
            message(FATAL_ERROR
                "gsp_add_bundle: BUNDLE_MAX_BYTES requires a matching GSPC with "
                "bundle_byte_budget and cli_resource_overrides support. Update/rebuild GSPC together with this component.")
        endif()
        list(APPEND bundle_override_args --bundle-max-bytes "${ARG_BUNDLE_MAX_BYTES}")
    endif()
    if(DEFINED ARG_STATIC_BAKE_MAX_BYTES AND NOT "${ARG_STATIC_BAKE_MAX_BYTES}" STREQUAL "")
        if(NOT ARG_STATIC_BAKE_MAX_BYTES MATCHES "^[0-9]+$")
            message(FATAL_ERROR "gsp_add_bundle: STATIC_BAKE_MAX_BYTES must be a non-negative integer (got '${ARG_STATIC_BAKE_MAX_BYTES}')")
        endif()
        get_property(gsp_cli_overrides GLOBAL PROPERTY ESP_GSPC_CLI_RESOURCE_OVERRIDES)
        if(NOT gsp_cli_overrides STREQUAL "1")
            message(FATAL_ERROR
                "gsp_add_bundle: STATIC_BAKE_MAX_BYTES requires a matching GSPC with "
                "cli_resource_overrides support. Update/rebuild GSPC together with this component.")
        endif()
        list(APPEND bundle_override_args --static-bake-max-bytes "${ARG_STATIC_BAKE_MAX_BYTES}")
    endif()
    if(ARG_IMAGE_PNG OR ARG_IMAGE_PNG8 OR ARG_IMAGE_ALPHA_TRIM OR ARG_DEFLATE_ZOPFLI OR ARG_ANIMATION_EAF4)
        get_property(gsp_media_options GLOBAL PROPERTY ESP_GSPC_MEDIA_OPTIONS)
        if(NOT gsp_media_options)
            message(FATAL_ERROR "gsp_add_bundle: media compression or trimming requires GSPC 0.13.0 or later")
        endif()
    endif()
    if(ARG_IMAGE_ALPHA_TRIM)
        list(APPEND bundle_override_args --image-alpha-trim)
    endif()
    if(ARG_IMAGE_PNG)
        if(DEFINED CONFIG_ESP_GSP_ENABLE_PNG AND NOT CONFIG_ESP_GSP_ENABLE_PNG)
            message(FATAL_ERROR
                "gsp_add_bundle: IMAGE_PNG conflicts with CONFIG_ESP_GSP_ENABLE_PNG=n")
        endif()
        list(APPEND bundle_override_args --image-png)
    endif()
    if(ARG_IMAGE_PNG8)
        if(DEFINED CONFIG_ESP_GSP_ENABLE_PNG AND NOT CONFIG_ESP_GSP_ENABLE_PNG)
            message(FATAL_ERROR
                "gsp_add_bundle: IMAGE_PNG8 conflicts with CONFIG_ESP_GSP_ENABLE_PNG=n")
        endif()
        list(APPEND bundle_override_args --image-png8)
    endif()
    if(ARG_DEFLATE_ZOPFLI)
        list(APPEND bundle_override_args --deflate-zopfli)
    endif()
    if(ARG_ANIMATION_EAF4)
        if(DEFINED CONFIG_ESP_GSP_ENABLE_EAF AND NOT CONFIG_ESP_GSP_ENABLE_EAF)
            message(FATAL_ERROR
                "gsp_add_bundle: ANIMATION_EAF4 conflicts with CONFIG_ESP_GSP_ENABLE_EAF=n")
        endif()
        list(APPEND bundle_override_args --animation-eaf4)
    endif()

    set(i18n_args "")
    set(i18n_deps "")
    if(ARG_I18N OR ARG_LOCALE OR ARG_FALLBACK_LOCALE OR ARG_I18N_STRICT)
        get_property(gsp_localization GLOBAL PROPERTY ESP_GSPC_LOCALIZATION)
        if(NOT gsp_localization)
            message(FATAL_ERROR "gsp_add_bundle: I18N requires GSPC 0.13.0 or later")
        endif()
        if(NOT ARG_I18N OR NOT ARG_LOCALE)
            message(FATAL_ERROR "gsp_add_bundle: I18N and LOCALE must be supplied together")
        endif()
        get_filename_component(i18n_abs "${ARG_I18N}" ABSOLUTE
            BASE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
        if(NOT EXISTS "${i18n_abs}")
            message(FATAL_ERROR "gsp_add_bundle: I18N path does not exist: ${i18n_abs}")
        endif()
        list(APPEND i18n_args --i18n "${i18n_abs}" --locale "${ARG_LOCALE}")
        if(ARG_FALLBACK_LOCALE)
            list(APPEND i18n_args --fallback-locale "${ARG_FALLBACK_LOCALE}")
        endif()
        if(ARG_I18N_STRICT)
            list(APPEND i18n_args --i18n-strict)
        endif()
        if(IS_DIRECTORY "${i18n_abs}")
            esp_gsp_glob_literal(i18n_pattern "${i18n_abs}")
            file(GLOB i18n_deps CONFIGURE_DEPENDS LIST_DIRECTORIES FALSE "${i18n_pattern}/*.json")
        else()
            set(i18n_deps "${i18n_abs}")
        endif()
    endif()

    # A component's ordinary assets inherit the same target/profile decisions.
    get_target_property(previous_profile ${target} ESP_GSP_ASSET_PROFILE_ARGS)
    if(previous_profile AND NOT "${previous_profile}" STREQUAL "${profile_args}")
        set_property(TARGET ${target} PROPERTY ESP_GSP_ASSET_PROFILE_AMBIGUOUS TRUE)
    elseif(NOT previous_profile)
        set_property(TARGET ${target} PROPERTY ESP_GSP_ASSET_PROFILE_ARGS "${profile_args}")
        set_property(TARGET ${target} PROPERTY ESP_GSP_ASSET_PROFILE_DEPS "${profile_deps}")
    endif()

    esp_gsp_check_command_paths(${gspc_command} ${scene_paths} ${component_deps}
        ${profile_deps} ${dynamic_font_deps} ${i18n_args} ${i18n_deps})
    add_custom_command(
        OUTPUT "${bundle_path}" "${api_header}" "${gen_dir}/${ARG_SYMBOL}_gsp.api.json"
               ${context_outputs} ${scene_api_headers}
        BYPRODUCTS ${scene_api_byproducts}
        COMMAND ${CMAKE_COMMAND} -E env "GSPC_RESOURCE_SUMMARY=pretty"
                ${gspc_command} compile ${scene_paths}
                ${component_args} ${profile_args} ${bundle_override_args} ${i18n_args}
                -o "${bundle_path}"
                --gen-dir "${gen_dir}" --depfile "${bundle_depfile}"
                --api-header "${api_header}" --symbol "${ARG_SYMBOL}"
                ${deployable_args}
                ${dynamic_font_api_args} ${bundle_config_args}
                ${slot_limit_args}
        DEPENDS ${scene_paths} ${component_deps} ${profile_deps} ${dynamic_font_deps}
                ${i18n_deps}
                ${gsp_example_assets_target}
                ${gspc_dependencies} ${gspc_source_deps}
        DEPFILE "${bundle_depfile}"
        COMMENT "gspc: compiling ${ARG_SYMBOL}.gspb"
        VERBATIM)
    list(LENGTH scene_paths scene_count)
    message(STATUS
        "gsp_add_bundle: ${scene_count} JSON scene(s) -> ${bundle_path}")
    message(STATUS
        "gsp_add_bundle: application header -> ${api_header}")
    if(context_outputs)
        message(STATUS "gsp_add_bundle: compilation context -> ${context_outputs}")
    endif()

    set(embed_s "${gen_dir}/${ARG_SYMBOL}_embed.S")
    set(GSP_BUNDLE_SYMBOL "${ARG_SYMBOL}")
    set(GSP_BUNDLE_PATH "${bundle_path}")
    configure_file("${gsp_root}/cmake/gsp_embed.S.in"
                   "${embed_s}" @ONLY)
    set_property(SOURCE "${embed_s}" APPEND PROPERTY
        OBJECT_DEPENDS "${bundle_path}")
    if(ARG_DYNAMIC_FONT)
        set(dynamic_font_embed_s
            "${gen_dir}/${ARG_SYMBOL}_dynamic_font_embed.S")
        set(GSP_BUNDLE_SYMBOL "${dynamic_font_symbol}")
        set(GSP_BUNDLE_PATH "${dynamic_font_abs}")
        configure_file("${gsp_root}/cmake/gsp_embed.S.in"
                       "${dynamic_font_embed_s}" @ONLY)
        set_property(SOURCE "${dynamic_font_embed_s}" APPEND PROPERTY
            OBJECT_DEPENDS "${dynamic_font_abs}")
    endif()

    # Sources including the generated headers must build after the
    # compile step (parallel-build ordering).
    add_custom_target(${target}_gsp_${ARG_SYMBOL}
        DEPENDS "${bundle_path}" "${api_header}" "${gen_dir}/${ARG_SYMBOL}_gsp.api.json"
                ${context_outputs} ${scene_api_headers})
    add_dependencies(${target} ${target}_gsp_${ARG_SYMBOL})
    set_property(GLOBAL APPEND PROPERTY ESP_GSP_RUNTIME_BUNDLES "${bundle_path}")
    set_property(GLOBAL APPEND PROPERTY ESP_GSP_RUNTIME_BUNDLE_TARGETS "${target}_gsp_${ARG_SYMBOL}")
    _esp_gsp_register_feature_report()

    target_sources(${target} PRIVATE "${embed_s}" ${dynamic_font_embed_s})
    # Generated headers land in the per-scene gen dirs.
    set(include_dirs "${gen_dir}")
    math(EXPR last "${scene_count} - 1")
    foreach(index RANGE ${last})
        list(APPEND include_dirs "${gen_dir}/scene${index}")
    endforeach()
    target_include_directories(${target} PRIVATE ${include_dirs})
endfunction()

# gsp_add_assets(<component_lib> MANIFEST assets.json [SYMBOL media]
#                [PIXEL_FORMAT rgb565|rgb888] [PROFILE target.yaml])
# Emits a copy-ready external package and generated names; never embeds payloads.
function(gsp_add_assets target)
    get_property(runtime_finalized GLOBAL PROPERTY ESP_GSP_RUNTIME_FINALIZED)
    if(runtime_finalized)
        message(FATAL_ERROR "gsp_add_assets: register packages before the deferred runtime specialization step")
    endif()
    cmake_parse_arguments(ARG "" "MANIFEST;SYMBOL;PIXEL_FORMAT;PROFILE" "" ${ARGN})
    if(ARG_UNPARSED_ARGUMENTS OR NOT ARG_MANIFEST)
        message(FATAL_ERROR "gsp_add_assets: provide MANIFEST assets.json")
    endif()
    if(NOT ARG_SYMBOL)
        set(ARG_SYMBOL assets)
    endif()
    if(NOT ARG_SYMBOL MATCHES "^[A-Za-z_][A-Za-z0-9_]*$")
        message(FATAL_ERROR "gsp_add_assets: SYMBOL must be a C identifier")
    endif()
    get_filename_component(gsp_root "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/.." ABSOLUTE)
    include("${gsp_root}/cmake/gsp_example_assets.cmake")
    gsp_example_assets_prepare("${gsp_root}" gsp_example_assets_target)
    include("${gsp_root}/cmake/gsp_toolchain.cmake")
    include("${gsp_root}/cmake/gsp_compatibility.cmake")
    get_property(gspc_command GLOBAL PROPERTY ESP_GSPC_COMMAND)
    if(NOT gspc_command)
        esp_gsp_resolve_gspc("${gsp_root}" gspc_command gspc_dependencies gspc_source)
        message(STATUS "esp-gsp: compiler ${gspc_command} (${gspc_source}); component ${gsp_root}")
        esp_gsp_check_gspc_command(gspc_version ${gspc_command})
    else()
        get_property(gspc_dependencies GLOBAL PROPERTY ESP_GSPC_DEPENDENCIES)
    endif()
    get_filename_component(manifest "${ARG_MANIFEST}" ABSOLUTE BASE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
    get_filename_component(asset_dir "${manifest}" DIRECTORY)
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${manifest}")
    file(READ "${manifest}" manifest_json)
    string(JSON count LENGTH "${manifest_json}" assets)
    set(dependencies "${manifest}")
    if(count GREATER 0)
        math(EXPR last "${count} - 1")
        foreach(index RANGE 0 ${last})
            string(JSON source GET "${manifest_json}" assets ${index} src)
            get_filename_component(source "${source}" ABSOLUTE BASE_DIR "${asset_dir}")
            list(APPEND dependencies "${source}")
        endforeach()
    endif()
    get_target_property(inherited_profile ${target} ESP_GSP_ASSET_PROFILE_ARGS)
    get_target_property(ambiguous_profile ${target} ESP_GSP_ASSET_PROFILE_AMBIGUOUS)
    if(NOT ARG_PROFILE AND NOT ARG_PIXEL_FORMAT AND ambiguous_profile)
        message(FATAL_ERROR "gsp_add_assets: this component has different bundle profiles; choose PIXEL_FORMAT or PROFILE explicitly")
    endif()
    if(ARG_PROFILE)
        get_filename_component(profile "${ARG_PROFILE}" ABSOLUTE BASE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
        set(profile_args --profile "${profile}")
        list(APPEND dependencies "${profile}")
    elseif(NOT ARG_PIXEL_FORMAT AND inherited_profile)
        # gsp_add_bundle already applied the CONFIG_ESP_GSP_ENABLE_JPEG=n
        # constraint to this list before storing it, so it carries
        # --disable-jpeg whenever it needs to.
        set(profile_args ${inherited_profile})
        get_target_property(inherited_deps ${target} ESP_GSP_ASSET_PROFILE_DEPS)
        if(inherited_deps)
            list(APPEND dependencies ${inherited_deps})
        endif()
    else()
        if(NOT ARG_PIXEL_FORMAT)
            set(ARG_PIXEL_FORMAT rgb565)
        endif()
        set(profile_args --platform-soc "${IDF_TARGET}" --pixel-format "${ARG_PIXEL_FORMAT}")
        _esp_gsp_profile_psram(profile_psram "")
        if(profile_psram)
            list(APPEND profile_args --psram)
        endif()
        set(decoded_cache_available FALSE)
        if(CONFIG_ESP_GSP_ENABLE_IMAGE_CACHE AND profile_psram)
            set(decoded_cache_available TRUE)
        endif()
        _esp_gsp_jpeg_profile_args(jpeg_profile_args
            "${decoded_cache_available}")
        list(APPEND profile_args ${jpeg_profile_args})
    endif()
    _esp_gsp_apply_jpeg_disable_constraint(profile_args)
    _esp_gsp_apply_animation_deflate_constraint(profile_args)
    if(gspc_command STREQUAL "${gsp_root}/ci/gspc-dev")
        esp_gsp_glob_literal(gspc_pattern "${gsp_root}/tools/gspc")
        file(GLOB_RECURSE source_deps CONFIGURE_DEPENDS
            "${gspc_pattern}/*.rs" "${gspc_pattern}/*/Cargo.toml")
        list(APPEND dependencies ${source_deps} "${gsp_root}/tools/gspc/Cargo.lock")
    endif()
    set(gen_dir "${CMAKE_CURRENT_BINARY_DIR}/gsp_assets_${ARG_SYMBOL}")
    set(package "${gen_dir}/${ARG_SYMBOL}.gspb")
    set(header "${gen_dir}/${ARG_SYMBOL}.h")
    esp_gsp_check_command_paths(${gspc_command} ${dependencies})
    add_custom_command(OUTPUT "${package}" "${header}"
        COMMAND ${gspc_command} assets "${manifest}" ${profile_args}
                --symbol "${ARG_SYMBOL}" -o "${package}" --depfile "${gen_dir}/${ARG_SYMBOL}.d"
        DEPENDS ${dependencies} ${gsp_example_assets_target}
                ${gspc_dependencies}
        BYPRODUCTS "${gen_dir}/${ARG_SYMBOL}.deps.json"
        DEPFILE "${gen_dir}/${ARG_SYMBOL}.d"
        COMMENT "gspc: exporting external assets ${ARG_SYMBOL}"
        VERBATIM)
    add_custom_target(gsp_assets_${ARG_SYMBOL} DEPENDS "${package}" "${header}")
    add_dependencies(${target} gsp_assets_${ARG_SYMBOL})
    set_property(GLOBAL APPEND PROPERTY ESP_GSP_RUNTIME_BUNDLES "${package}")
    set_property(GLOBAL APPEND PROPERTY ESP_GSP_RUNTIME_BUNDLE_TARGETS "gsp_assets_${ARG_SYMBOL}")
    _esp_gsp_register_feature_report()
    target_include_directories(${target} PRIVATE "${gen_dir}")
    message(STATUS "esp-gsp: copy external asset package from ${package} to your mounted filesystem")
endfunction()
