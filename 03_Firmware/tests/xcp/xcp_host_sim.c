#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "xcp.h"

static void SimCanTx(uint32_t can_id, const uint8_t *data, uint8_t dlc)
{
    uint8_t i;

    printf("TX %03X %u", (unsigned int)can_id, (unsigned int)dlc);
    for (i = 0U; i < dlc; i++)
    {
        printf(" %02X", (unsigned int)data[i]);
    }
    printf("\n");
    fflush(stdout);
}

static void SimPrintReady(void)
{
    printf("READY\n");
    fflush(stdout);
}

int main(void)
{
    char line[256];
    char *tokens[16];
    char *token;
    int tokenCount;
    uint32_t canId;
    uint32_t timestamp;
    uint8_t dlc;
    uint8_t data[8];
    uint8_t i;

    Xcp_Init();
    Xcp_CanPort_Init(SimCanTx);
    SimPrintReady();

    while (fgets(line, (int)sizeof(line), stdin) != 0)
    {
        tokenCount = 0;
        token = strtok(line, " \t\r\n");
        while ((token != 0) && (tokenCount < 16))
        {
            tokens[tokenCount] = token;
            tokenCount++;
            token = strtok(0, " \t\r\n");
        }

        if (tokenCount == 0)
        {
            continue;
        }

        if (strcmp(tokens[0], "QUIT") == 0)
        {
            printf("BYE\n");
            fflush(stdout);
            break;
        }
        else if (strcmp(tokens[0], "PING") == 0)
        {
            printf("PONG\n");
            fflush(stdout);
        }
        else if ((strcmp(tokens[0], "RX") == 0) && (tokenCount >= 3))
        {
            canId = (uint32_t)strtoul(tokens[1], 0, 16);
            dlc = (uint8_t)atoi(tokens[2]);
            memset(data, 0, sizeof(data));
            if (dlc > 8U)
            {
                dlc = 8U;
            }
            for (i = 0U; i < dlc; i++)
            {
                if ((int)i + 3 < tokenCount)
                {
                    data[i] = (uint8_t)strtoul(tokens[3 + i], 0, 16);
                }
            }
            Xcp_OnCanRxFrame(canId, data, dlc);
            printf("DONE\n");
            fflush(stdout);
        }
        else if ((strcmp(tokens[0], "TICK") == 0) && (tokenCount >= 2))
        {
            timestamp = (uint32_t)strtoul(tokens[1], 0, 10);
            Xcp_Measurement_DemoTick(timestamp);
            Xcp_MainFunction(timestamp);
            printf("DONE\n");
            fflush(stdout);
        }
        else
        {
            printf("ERROR bad command\n");
            fflush(stdout);
        }
    }

    return 0;
}
