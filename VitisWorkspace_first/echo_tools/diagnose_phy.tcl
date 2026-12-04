connect -url tcp:127.0.0.1:3121
targets -set -filter {name == "ARM Cortex-A9 MPCore #0" && jtag_cable_serial == "210393AD763CA"}
stop
proc phyread {phy reg} {
    mwr 0xe000b034 [expr {0x60020000 | ($phy << 23) | ($reg << 18)}]
    after 5
    return [expr {[lindex [mrd -value 0xe000b034] 0] & 0xffff}]
}
foreach phy {0 1 2 3 7 31} {
    puts [format "PHY%d id=%04x:%04x control=%04x status=%04x,%04x special=%04x" $phy [phyread $phy 2] [phyread $phy 3] [phyread $phy 0] [phyread $phy 1] [phyread $phy 1] [phyread $phy 17]]
}
con
disconnect
exit
