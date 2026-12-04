/*
 * Copyright (C) 2016 - 2019 Xilinx, Inc.
 * All rights reserved.
 *
 * Redistribution and use in source and binary forms, with or without modification,
 * are permitted provided that the following conditions are met:
 *
 * 1. Redistributions of source code must retain the above copyright notice,
 *    this list of conditions and the following disclaimer.
 * 2. Redistributions in binary form must reproduce the above copyright notice,
 *    this list of conditions and the following disclaimer in the documentation
 *    and/or other materials provided with the distribution.
 * 3. The name of the author may not be used to endorse or promote products
 *    derived from this software without specific prior written permission.
 *
 * THIS SOFTWARE IS PROVIDED BY THE AUTHOR ``AS IS'' AND ANY EXPRESS OR IMPLIED
 * WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF
 * MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT
 * SHALL THE AUTHOR BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL,
 * EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT
 * OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
 * INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
 * CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING
 * IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY
 * OF SUCH DAMAGE.
 *
 */

#include <stdio.h>
#include "FreeRTOS.h"
#include "task.h"
#include "xparameters.h"
#include "xgpiops.h"
#include "sleep.h"
#include "xil_printf.h"
#include "lwip/init.h"
#include "lwip/sys.h"
#include "lwip/ip4_addr.h"
#include "netif/xadapter.h"
#include "platform_config.h"
#include "network_config.h"

#if LWIP_DHCP || LWIP_IPV6
#error This application requires IPv4 and lwip_dhcp=false in the BSP.
#endif

#define NETWORK_STACK_WORDS 1536
#define PHY_RESET_MIO 9U

static struct netif server_netif;
void echo_application_thread(void *argument);
/* The installed 2023.1 BSP does not start this unless OS_IS_FREERTOS is set. */
void link_detect_thread(void *argument);
void eth_link_detect(struct netif *netif);

/* Eclypse Z7 RTL8211E PHY: active-low reset on PS MIO9. */
static int reset_ethernet_phy(void)
{
    XGpioPs gpio;
    XGpioPs_Config *config = XGpioPs_LookupConfig(XPAR_XGPIOPS_0_DEVICE_ID);
    if (config == NULL ||
        XGpioPs_CfgInitialize(&gpio, config, config->BaseAddr) != XST_SUCCESS) {
        return -1;
    }
    XGpioPs_SetDirectionPin(&gpio, PHY_RESET_MIO, 1);
    XGpioPs_SetOutputEnablePin(&gpio, PHY_RESET_MIO, 1);
    XGpioPs_WritePin(&gpio, PHY_RESET_MIO, 0);
    usleep(10000);
    XGpioPs_WritePin(&gpio, PHY_RESET_MIO, 1);
    usleep(100000);
    return 0;
}

static void network_thread(void *argument)
{
    ip_addr_t address, mask, gateway;
    unsigned char mac[] = ECHO_MAC_BYTES;
    (void)argument;

    xil_printf("\r\nEclypse Z7: FreeRTOS + lwIP TCP Echo Server\r\n");
    if (!ECHO_NETWORK_CONFIGURED ||
        !ip4addr_aton(ECHO_BOARD_IP, &address) ||
        !ip4addr_aton(ECHO_NETMASK, &mask) ||
        !ip4addr_aton(ECHO_GATEWAY, &gateway)) {
        xil_printf("ERROR: Configure network_config.h and rebuild first.\r\n");
        vTaskDelete(NULL);
        return;
    }
    xil_printf("Board IP: %s\r\nNetmask: %s\r\nGateway: %s\r\n",
               ECHO_BOARD_IP, ECHO_NETMASK, ECHO_GATEWAY);
    xil_printf("MAC: %02x:%02x:%02x:%02x:%02x:%02x\r\n",
               mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);

    if (xemac_add(&server_netif, &address, &mask, &gateway, mac,
                  PLATFORM_EMAC_BASEADDR) == NULL) {
        xil_printf("ERROR: Ethernet initialization failed.\r\n");
        vTaskDelete(NULL);
        return;
    }
    netif_set_default(&server_netif);
    netif_set_up(&server_netif);
    /* Refresh the initial LINK_UP flag even if PHY setup timed out. */
    eth_link_detect(&server_netif);
    if (sys_thread_new("eth_link", link_detect_thread, &server_netif,
                       NETWORK_STACK_WORDS, DEFAULT_THREAD_PRIO) == NULL) {
        xil_printf("ERROR: Cannot create Ethernet link monitor.\r\n");
        vTaskDelete(NULL);
        return;
    }
    if (sys_thread_new("eth_rx", (void (*)(void *))xemacif_input_thread,
                       &server_netif, NETWORK_STACK_WORDS,
                       DEFAULT_THREAD_PRIO) == NULL) {
        xil_printf("ERROR: Cannot create Ethernet receive task.\r\n");
        vTaskDelete(NULL);
        return;
    }
    if (!netif_is_link_up(&server_netif)) {
        xil_printf("Waiting for Ethernet link. Check cable and switch.\r\n");
    }
    while (!netif_is_link_up(&server_netif)) {
        vTaskDelay(pdMS_TO_TICKS(500));
    }
    if (sys_thread_new("echo_listen", echo_application_thread, NULL,
                       NETWORK_STACK_WORDS, DEFAULT_THREAD_PRIO) == NULL) {
        xil_printf("ERROR: Cannot create echo listener task.\r\n");
    }
    vTaskDelete(NULL);
}

static void startup_thread(void *argument)
{
    (void)argument;
    /* AMD's FreeRTOS port initializes tcpip_thread inside lwip_init(). */
    lwip_init();
    if (sys_thread_new("network", network_thread, NULL,
                       NETWORK_STACK_WORDS, DEFAULT_THREAD_PRIO) == NULL) {
        xil_printf("ERROR: Cannot create network task.\r\n");
    }
    vTaskDelete(NULL);
}

int main(void)
{
    if (reset_ethernet_phy() != 0) {
        xil_printf("ERROR: Cannot reset Ethernet PHY on MIO9.\r\n");
        return 1;
    }
    if (sys_thread_new("startup", startup_thread, NULL,
                       NETWORK_STACK_WORDS, DEFAULT_THREAD_PRIO) == NULL) {
        xil_printf("ERROR: Cannot create startup task.\r\n");
        return 1;
    }
    vTaskStartScheduler();
    xil_printf("ERROR: FreeRTOS scheduler could not start.\r\n");
    for (;;) { }
}
