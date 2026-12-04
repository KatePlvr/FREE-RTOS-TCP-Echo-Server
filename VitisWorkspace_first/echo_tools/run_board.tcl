# Load into volatile FPGA configuration and DDR over JTAG; does not write flash.
set workspace [file normalize [file join [file dirname [info script]] ..]]
set cable_serial 210393AD763CA
set bitstream "$workspace/base_project/hw/design_1_wrapper.bit"
set elf "$workspace/tcp_echo_server/Debug/tcp_echo_server.elf"
if {[catch {
    if {![file exists $elf]} { error "Build tcp_echo_server first." }
    connect -url tcp:127.0.0.1:3121
    targets -set -filter [format {name == "APU" && jtag_cable_serial == "%s"} $cable_serial]
    rst -system
    after 1000
    targets -set -filter [format {name == "xc7z020" && jtag_cable_serial == "%s"} $cable_serial]
    fpga -file $bitstream
    targets -set -filter [format {name == "ARM Cortex-A9 MPCore #0" && jtag_cable_serial == "%s"} $cable_serial]
    stop
    source "$workspace/base_project/hw/ps7_init.tcl"
    ps7_init
    ps7_post_config
    dow $elf
    con
    puts "ECHO_STARTED: Wait for the READY message on UART COM7, 115200 8N1."
} message options]} {
    puts stderr "BOARD START FAILED: $message"
    puts stderr [dict get $options -errorinfo]
    exit 1
}
disconnect
exit 0
