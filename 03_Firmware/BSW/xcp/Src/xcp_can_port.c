#include "xcp.h"
#include <string.h>

static Xcp_CanTxHook g_xcpCanTxHook = 0;

void Xcp_CanPort_Init(Xcp_CanTxHook tx_hook)
{
    g_xcpCanTxHook = tx_hook;
}

static void Xcp_CanPort_SendFrame(uint32_t can_id,
                                  const uint8_t *data,
                                  uint8_t length)
{
    uint8_t payload[XCP_MAX_DTO];

    if (g_xcpCanTxHook == 0)
    {
        return;
    }

    memset(payload, 0, sizeof(payload));
    if ((data != 0) && (length > 0U))
    {
        if (length > XCP_MAX_DTO)
        {
            length = XCP_MAX_DTO;
        }
        memcpy(payload, data, (size_t)length);
    }

    g_xcpCanTxHook(can_id, payload, XCP_MAX_DTO);
}

void Xcp_CanPort_SendResponse(const uint8_t *data, uint8_t len)
{
    Xcp_CanPort_SendFrame(XCP_RES_CAN_ID, data, len);
}

void Xcp_CanPort_SendDto(const uint8_t *data, uint8_t len)
{
    Xcp_CanPort_SendFrame(XCP_DAQ_CAN_ID, data, len);
}

void Xcp_OnCanRxFrame(uint32_t can_id, const uint8_t *data, uint8_t dlc)
{
    if ((data == 0) || (dlc == 0U))
    {
        return;
    }

    if (can_id == XCP_CRO_CAN_ID)
    {
        Xcp_OnCtoFrame(data, dlc);
    }
}
