set workspace [file normalize [file join [file dirname [info script]] ..]]
if {[catch {
    setws $workspace
    app build -name tcp_echo_server
    puts [exec make -C "$workspace/tcp_echo_server/Debug" all 2>@1]
    puts "ECHO_APP_BUILD_PASSED"
} message options]} {
    puts stderr "APP BUILD FAILED: $message"
    puts stderr [dict get $options -errorinfo]
    exit 1
}
exit 0
