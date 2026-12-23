# SPDX-FileCopyrightText: 2026 Espressif Systems (Shanghai) CO LTD
# SPDX-License-Identifier: LicenseRef-Espressif-Modified-MIT

# Device and PC builds consume the same manifest and generated primary scene.
function(bench_prepare_scene python source output)
    get_filename_component(source "${source}" ABSOLUTE)
    set(dir "${CMAKE_CURRENT_FUNCTION_LIST_DIR}")
    set(scene "${CMAKE_CURRENT_BINARY_DIR}/benchmark/bench.json")
    set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS
        "${source}" "${dir}/applications.py" "${dir}/make_showcase.py"
        "${dir}/../main/bench_cases.inc")
    execute_process(COMMAND "${python}" -B "${dir}/applications.py" "${source}" "${scene}"
        COMMAND_ERROR_IS_FATAL ANY)
    set(${output} "${scene}" PARENT_SCOPE)
endfunction()
