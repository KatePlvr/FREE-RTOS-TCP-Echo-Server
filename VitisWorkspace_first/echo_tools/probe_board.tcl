if {[catch {
    connect -url tcp:127.0.0.1:3121
    puts [targets]
} message options]} {
    puts stderr "JTAG PROBE FAILED: $message"
    exit 1
}
exit 0
