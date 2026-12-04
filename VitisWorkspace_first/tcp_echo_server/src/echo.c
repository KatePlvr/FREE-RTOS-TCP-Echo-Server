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

#include <stdint.h>
#include <string.h>
#include "FreeRTOS.h"
#include "task.h"
#include "semphr.h"
#include "lwip/sockets.h"
#include "lwip/sys.h"
#include "xil_printf.h"
#include "network_config.h"

#define MAX_CLIENTS 4
#define CLIENT_STACK_WORDS 1536
#define RECEIVE_BUFFER_SIZE 2048

static SemaphoreHandle_t client_slots;

static void process_echo_request(void *argument)
{
    int client = *(int *)argument;
    unsigned char buffer[RECEIVE_BUFFER_SIZE];
    int received;
    vPortFree(argument);

    /* TCP is a byte stream. Echo all bytes, including NUL and "quit". */
    while ((received = lwip_recv(client, buffer, sizeof(buffer), 0)) > 0) {
        int sent = 0;
        while (sent < received) {
            int count = lwip_send(client, buffer + sent, received - sent, 0);
            if (count <= 0) {
                xil_printf("Client %d: send failed.\r\n", client);
                goto finished;
            }
            sent += count;
        }
    }
    if (received < 0) {
        xil_printf("Client %d: receive failed.\r\n", client);
    }
finished:
    lwip_close(client);
    xSemaphoreGive(client_slots);
    xil_printf("Client %d disconnected.\r\n", client);
    vTaskDelete(NULL);
}

void echo_application_thread(void *argument)
{
    struct sockaddr_in address;
    int listener;
    (void)argument;

    client_slots = xSemaphoreCreateCounting(MAX_CLIENTS, MAX_CLIENTS);
    if (client_slots == NULL) {
        xil_printf("ERROR: Cannot allocate client semaphore.\r\n");
        vTaskDelete(NULL);
        return;
    }
    listener = lwip_socket(AF_INET, SOCK_STREAM, 0);
    if (listener < 0) {
        xil_printf("ERROR: Cannot create TCP listening socket.\r\n");
        goto failed;
    }
    memset(&address, 0, sizeof(address));
    address.sin_family = AF_INET;
    address.sin_port = htons(ECHO_PORT);
    address.sin_addr.s_addr = INADDR_ANY;
    if (lwip_bind(listener, (struct sockaddr *)&address, sizeof(address)) < 0 ||
        lwip_listen(listener, MAX_CLIENTS) < 0) {
        xil_printf("ERROR: Cannot bind/listen on TCP port %d.\r\n", ECHO_PORT);
        lwip_close(listener);
        goto failed;
    }
    xil_printf("READY: TCP echo server listening on %s:%d (up to %d clients).\r\n",
               ECHO_BOARD_IP, ECHO_PORT, MAX_CLIENTS);

    for (;;) {
        int *context;
        int client = lwip_accept(listener, NULL, NULL);
        if (client < 0) {
            vTaskDelay(pdMS_TO_TICKS(100));
            continue;
        }
        if (xSemaphoreTake(client_slots, 0) != pdTRUE) {
            xil_printf("Busy: all %d client slots are in use.\r\n", MAX_CLIENTS);
            lwip_close(client);
            continue;
        }
        context = pvPortMalloc(sizeof(*context));
        if (context == NULL) {
            lwip_close(client);
            xSemaphoreGive(client_slots);
            continue;
        }
        *context = client;
        /* Each worker owns a separate socket argument, freed when it starts. */
        if (sys_thread_new("echo_client", process_echo_request, context,
                           CLIENT_STACK_WORDS, DEFAULT_THREAD_PRIO) == NULL) {
            vPortFree(context);
            lwip_close(client);
            xSemaphoreGive(client_slots);
            xil_printf("ERROR: Cannot allocate echo client task.\r\n");
        } else {
            xil_printf("Client %d connected.\r\n", client);
        }
    }
failed:
    vSemaphoreDelete(client_slots);
    vTaskDelete(NULL);
}
