set workspace [file normalize [file join [file dirname [info script]] ..]]
if {[catch {
    setws $workspace
    app config -name tcp_echo_server include-path "$workspace/base_project/export/base_project/sw/base_project/freertos_domain/bspinclude/include/lwip"
    app build -name tcp_echo_server
    puts [exec make -C "$workspace/tcp_echo_server/Debug" all 2>@1]
    puts "PHY_BUILD_PASSED"
} message options]} {
    puts stderr "PHY BUILD FAILED: $message"
    puts stderr [dict get $options -errorinfo]
    exit 1
}
exit 0
