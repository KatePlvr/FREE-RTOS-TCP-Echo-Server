set workspace [file normalize [file join [file dirname [info script]] ..]]
if {[catch {
    setws $workspace
    platform active base_project
    if {![file exists "$workspace/base_project/ps7_cortexa9_0/freertos_domain"]} { domain create -name freertos_domain -os freertos10_xilinx -proc ps7_cortexa9_0 }
    domain active freertos_domain
    bsp setlib -name lwip213

    bsp config lwip_dhcp false
    bsp config api_mode SOCKET_API
    bsp config stdin ps7_uart_0
    bsp config stdout ps7_uart_0
    bsp config total_heap_size 262144
    platform write
    platform generate -domains freertos_domain
    if {![file exists "$workspace/tcp_echo_server/.project"]} {
        app create -name tcp_echo_server -platform base_project -domain freertos_domain -template {FreeRTOS lwIP Echo Server}
    }
    app config -name tcp_echo_server include-path "$workspace/base_project/export/base_project/sw/base_project/freertos_domain/bspinclude/include/lwip"
    puts "ECHO_PROJECT_CREATED"
} message options]} {
    puts stderr "SETUP FAILED: $message"
    puts stderr [dict get $options -errorinfo]
    exit 1
}
exit 0

