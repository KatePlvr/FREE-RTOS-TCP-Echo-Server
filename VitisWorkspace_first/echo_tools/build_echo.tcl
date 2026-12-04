set workspace [file normalize [file join [file dirname [info script]] ..]]
if {[catch {
    setws $workspace
    platform active base_project
    domain active freertos_domain
    bsp config total_heap_size 262144
    platform write
    platform generate -domains freertos_domain
    app config -name tcp_echo_server build-config Debug
    app build -name tcp_echo_server
    # Vitis 2023.1 can return from app build without raising compiler errors.
    # Check make's exit status as well before reporting a usable ELF.
    puts [exec make -C "$workspace/tcp_echo_server/Debug" all 2>@1]
    puts "ECHO_BUILD_PASSED"
} message options]} {
    puts stderr "BUILD FAILED: $message"
    puts stderr [dict get $options -errorinfo]
    exit 1
}
exit 0
