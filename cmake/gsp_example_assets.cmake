# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT
#
# Example media is restored from the pinned archive when it is absent from a
# source checkout or an extracted example package.

set(ESP_GSP_EXAMPLE_ASSETS_DEFAULT_URL
    "https://dl.espressif.com/AE/esp-dev-kits/esp-gsp-scenario-assets-5cd0cc7ea9bd.tar.gz")
set(ESP_GSP_EXAMPLE_ASSETS_DEFAULT_SHA256
    "5cd0cc7ea9bd86fe7b64edcb21bfe1349f2e0785b16391585be2b7c4d9f48ca7")

# Standalone source-preview preparation uses the same archive and extractor as
# device builds. Including this module from a project only defines the helper.
if(CMAKE_SCRIPT_MODE_FILE STREQUAL CMAKE_CURRENT_LIST_FILE)
    get_filename_component(asset_component_root "${CMAKE_CURRENT_LIST_DIR}/.." ABSOLUTE)
    if(NOT DEFINED ASSET_CACHE_ROOT)
        set(ASSET_CACHE_ROOT "${asset_component_root}/.ci-build/example-assets")
    endif()
    set(ASSET_URL "${ESP_GSP_EXAMPLE_ASSETS_DEFAULT_URL}")
    set(ASSET_SHA256 "${ESP_GSP_EXAMPLE_ASSETS_DEFAULT_SHA256}")
    set(ASSET_ARCHIVE "${ASSET_CACHE_ROOT}/assets-${ASSET_SHA256}.tar.gz")
    set(ASSET_DESTINATION "${asset_component_root}/examples")
    set(ASSET_SENTINEL "${ASSET_DESTINATION}/scenarios/coffee_machine/scenes/assets/coffee_brew.png")
    set(ASSET_STAMP "${ASSET_CACHE_ROOT}/assets-${ASSET_SHA256}-preview.stamp")
    set(ASSET_SUBTREE "")
    set(ASSET_WIDGETS "")
    include("${CMAKE_CURRENT_LIST_DIR}/gsp_fetch_example_assets.cmake")
    return()
endif()

function(gsp_example_assets_prepare component_root out_target)
    set(${out_target} "" PARENT_SCOPE)
    if(NOT EXISTS "${component_root}/cmake/gsp_fetch_example_assets.cmake")
        return()
    endif()

    set(asset_subtree "${ESP_GSP_EXAMPLE_ASSETS_SUBTREE}")
    set(asset_widgets "")
    set(asset_fonts "${ESP_GSP_EXAMPLE_ASSETS_FONTS}")
    set(asset_destination "${component_root}/examples")
    set(asset_sentinel
        "${component_root}/examples/scenarios/coffee_machine/scenes/assets/coffee_brew.png")
    if(NOT "${asset_subtree}" STREQUAL "" OR asset_fonts)
        if(DEFINED ESP_GSP_EXAMPLE_ASSETS_DESTINATION AND
                NOT "${ESP_GSP_EXAMPLE_ASSETS_DESTINATION}" STREQUAL "")
            get_filename_component(asset_destination
                "${ESP_GSP_EXAMPLE_ASSETS_DESTINATION}" ABSOLUTE
                BASE_DIR "${CMAKE_CURRENT_SOURCE_DIR}")
        elseif(DEFINED PROJECT_DIR AND IS_DIRECTORY "${PROJECT_DIR}")
            set(asset_destination "${PROJECT_DIR}")
        else()
            set(asset_destination "${CMAKE_CURRENT_SOURCE_DIR}")
        endif()
    endif()
    if(NOT "${asset_subtree}" STREQUAL "")
        if(NOT DEFINED ESP_GSP_EXAMPLE_ASSETS_SENTINEL OR
                "${ESP_GSP_EXAMPLE_ASSETS_SENTINEL}" STREQUAL "")
            message(FATAL_ERROR
                "ESP_GSP_EXAMPLE_ASSETS_SENTINEL is required with "
                "ESP_GSP_EXAMPLE_ASSETS_SUBTREE")
        endif()
        # Release examples are detached from the component root. Their
        # CMakeLists.txt declares the archive subtree and local sentinel so
        # the same pinned archive can restore only that example in place.
        if(DEFINED ESP_GSP_EXAMPLE_ASSETS_WIDGETS)
            set(asset_widgets "${ESP_GSP_EXAMPLE_ASSETS_WIDGETS}")
        endif()
        if("${asset_subtree}" STREQUAL "performance/benchmark" OR
                "${asset_subtree}" STREQUAL "usage/effects")
            list(APPEND asset_widgets image carousel)
            list(REMOVE_DUPLICATES asset_widgets)
        endif()
        set(asset_sentinel "${asset_destination}/${ESP_GSP_EXAMPLE_ASSETS_SENTINEL}")
    elseif(NOT asset_fonts)
        # Only source-checkout scenario examples need the whole archive.
        # Published scenarios pass a subtree and local sentinel above.
        file(RELATIVE_PATH project_relative "${component_root}"
             "${CMAKE_CURRENT_SOURCE_DIR}")
        file(TO_CMAKE_PATH "${project_relative}" project_relative)
        if(NOT project_relative MATCHES "^examples/scenarios/[^/]+(/|$)")
            return()
        endif()
    endif()

    # A bundled shared font is copied locally; other fonts come from the
    # same verified archive as the example's images.
    foreach(font IN LISTS asset_fonts)
        if(NOT font MATCHES "^[A-Za-z0-9_.-]+\\.(ttf|otf)$")
            message(FATAL_ERROR "Invalid example font filename: ${font}")
        endif()
        set(shared_font "${component_root}/examples/common/fonts/${font}")
        if(EXISTS "${shared_font}")
            file(MAKE_DIRECTORY "${asset_destination}/fonts")
            configure_file("${shared_font}" "${asset_destination}/fonts/${font}" COPYONLY)
        elseif("${asset_subtree}" STREQUAL "")
            message(FATAL_ERROR "Bundled example font is missing: ${shared_font}")
        endif()
    endforeach()
    if(asset_fonts AND "${asset_subtree}" STREQUAL "")
        return()
    endif()

    set(force_fetch OFF)
    if(DEFINED ESP_GSP_EXAMPLE_ASSETS_FETCH AND ESP_GSP_EXAMPLE_ASSETS_FETCH)
        set(force_fetch ON)
    endif()
    if(NOT force_fetch AND EXISTS "${asset_sentinel}")
        set(asset_media_ready ON)
        foreach(font IN LISTS asset_fonts)
            if(NOT EXISTS "${asset_destination}/fonts/${font}")
                set(asset_media_ready OFF)
            endif()
        endforeach()
        foreach(widget IN LISTS asset_widgets)
            if("${widget}" STREQUAL "image")
                set(widget_sentinel
                    "${asset_destination}/assets/widgets/image/vector_planet.svg")
            elseif("${widget}" STREQUAL "carousel")
                set(widget_sentinel
                    "${asset_destination}/assets/widgets/carousel/home.svg")
            else()
                set(widget_sentinel "")
            endif()
            if(NOT "${widget_sentinel}" STREQUAL "" AND
                    NOT EXISTS "${widget_sentinel}")
                set(asset_media_ready OFF)
            endif()
        endforeach()
        if(asset_media_ready)
            return()
        endif()
    endif()

    set(asset_url "${ESP_GSP_EXAMPLE_ASSETS_DEFAULT_URL}")
    if(DEFINED ESP_GSP_EXAMPLE_ASSETS_URL AND
            NOT "${ESP_GSP_EXAMPLE_ASSETS_URL}" STREQUAL "")
        set(asset_url "${ESP_GSP_EXAMPLE_ASSETS_URL}")
    endif()
    set(asset_sha256 "${ESP_GSP_EXAMPLE_ASSETS_DEFAULT_SHA256}")
    if(DEFINED ESP_GSP_EXAMPLE_ASSETS_SHA256 AND
            NOT "${ESP_GSP_EXAMPLE_ASSETS_SHA256}" STREQUAL "")
        set(asset_sha256 "${ESP_GSP_EXAMPLE_ASSETS_SHA256}")
    endif()
    string(LENGTH "${asset_sha256}" asset_sha256_length)
    if(NOT asset_sha256_length EQUAL 64 OR
            NOT asset_sha256 MATCHES "^[0-9a-fA-F]+$")
        message(FATAL_ERROR
            "ESP_GSP_EXAMPLE_ASSETS_SHA256 must be a 64-character SHA256")
    endif()

    set(cache_root "${CMAKE_BINARY_DIR}/gsp_example_assets_cache")
    if(DEFINED ESP_GSP_EXAMPLE_ASSETS_CACHE_DIR AND
            NOT "${ESP_GSP_EXAMPLE_ASSETS_CACHE_DIR}" STREQUAL "")
        set(cache_root "${ESP_GSP_EXAMPLE_ASSETS_CACHE_DIR}")
    endif()
    set(archive "${cache_root}/assets-${asset_sha256}.tar.gz")
    string(MD5 subtree_hash "${asset_subtree}")
    set(stamp "${cache_root}/assets-${asset_sha256}-${subtree_hash}.stamp")
    string(SUBSTRING "${subtree_hash}" 0 12 target_suffix)
    set(target "gsp_example_assets_fetch_${target_suffix}")
    if(NOT TARGET ${target})
        add_custom_command(
            OUTPUT "${stamp}"
            COMMAND "${CMAKE_COMMAND}"
                "-DASSET_URL=${asset_url}"
                "-DASSET_SHA256=${asset_sha256}"
                "-DASSET_ARCHIVE=${archive}"
                "-DASSET_DESTINATION=${asset_destination}"
                "-DASSET_SENTINEL=${asset_sentinel}"
                "-DASSET_SUBTREE=${asset_subtree}"
                "-DASSET_WIDGETS=${asset_widgets}"
                "-DASSET_FONTS=${asset_fonts}"
                "-DASSET_STAMP=${stamp}"
                "-DASSET_CACHE_ROOT=${cache_root}"
                "-DASSET_OFFLINE=${ESP_GSP_EXAMPLE_ASSETS_OFFLINE}"
                -P "${component_root}/cmake/gsp_fetch_example_assets.cmake"
            DEPENDS "${component_root}/cmake/gsp_fetch_example_assets.cmake"
            COMMENT "esp-gsp: preparing example assets"
            VERBATIM)
        add_custom_target(${target} DEPENDS "${stamp}")
    endif()
    set(${out_target} "${target}" PARENT_SCOPE)
endfunction()
