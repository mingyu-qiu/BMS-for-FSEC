#include "xcp.h"
#include <string.h>

#define XCP_RESOURCE_DAQ           0x04U
#define XCP_COMM_MODE_OPTIONAL     0x80U
#define XCP_SESSION_DAQ_RUNNING    0x40U
#define XCP_DAQ_KEY_ABSOLUTE_ODT   0x00U
#define XCP_DAQ_LIST_PROPERTY_DAQ  0x04U
#define XCP_DAQ_EVENT_PROP_DAQ     0x04U
#define XCP_BUILD_CHECKSUM_ADD     0x03U

typedef struct
{
    uint8_t  bitOffset;
    uint8_t  size;
    uint8_t  addressExt;
    uint32_t address;
} Xcp_DaqEntry;

typedef struct
{
    uint8_t connected;
    uint8_t daqAllocated;
    uint8_t daqOdtCount[XCP_DAQ_LIST_MAX];
    uint8_t daqEntryCount[XCP_DAQ_LIST_MAX][XCP_DAQ_ODT_MAX];
    Xcp_DaqEntry daqEntries[XCP_DAQ_LIST_MAX][XCP_DAQ_ODT_MAX][XCP_DAQ_ENTRY_MAX];
    uint8_t daqMode[XCP_DAQ_LIST_MAX];
    uint16_t daqEvent[XCP_DAQ_LIST_MAX];
    uint8_t daqPrescaler[XCP_DAQ_LIST_MAX];
    uint8_t daqPriority[XCP_DAQ_LIST_MAX];
    uint8_t daqSelected[XCP_DAQ_LIST_MAX];
    uint8_t daqRunning;
    uint8_t daqPointerOdt;
    uint8_t daqPointerEntry;
    uint32_t mta;
    uint32_t timestampMs;
    uint32_t lastEventMs;
} Xcp_State;

static Xcp_State g_xcp;
static uint8_t g_response[XCP_MAX_CTO];

static uint16_t Xcp_ReadU16Le(const uint8_t *p)
{
    return (uint16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8));
}

static uint32_t Xcp_ReadU32Le(const uint8_t *p)
{
    return (uint32_t)p[0]
         | ((uint32_t)p[1] << 8)
         | ((uint32_t)p[2] << 16)
         | ((uint32_t)p[3] << 24);
}

static void Xcp_WriteU16Le(uint8_t *p, uint16_t value)
{
    p[0] = (uint8_t)(value & 0xFFU);
    p[1] = (uint8_t)((value >> 8) & 0xFFU);
}

static void Xcp_WriteU32Le(uint8_t *p, uint32_t value)
{
    p[0] = (uint8_t)(value & 0xFFU);
    p[1] = (uint8_t)((value >> 8) & 0xFFU);
    p[2] = (uint8_t)((value >> 16) & 0xFFU);
    p[3] = (uint8_t)((value >> 24) & 0xFFU);
}

static void Xcp_SendPositiveShort(void)
{
    g_response[0] = XCP_PID_RES;
    Xcp_CanPort_SendResponse(g_response, 1U);
}

static void Xcp_SendNegative(uint8_t errorCode)
{
    g_response[0] = XCP_PID_ERR;
    g_response[1] = errorCode;
    Xcp_CanPort_SendResponse(g_response, 2U);
}

static uint8_t Xcp_IsDaqActive(void)
{
    return (uint8_t)g_xcp.daqRunning;
}

static uint8_t Xcp_ValidateDaqOdt(uint16_t daq, uint8_t odt)
{
    if ((daq != 0U) || (daq >= XCP_DAQ_LIST_MAX))
    {
        return 0U;
    }
    if ((g_xcp.daqOdtCount[daq] == 0U) ||
        (odt >= g_xcp.daqOdtCount[daq]) ||
        (odt >= XCP_DAQ_ODT_MAX))
    {
        return 0U;
    }
    return 1U;
}

static uint8_t Xcp_ReadDaqPayload(const Xcp_DaqEntry *entry,
                                  uint8_t *destination)
{
    if ((entry->size == 0U) ||
        (entry->size > XCP_DAQ_ENTRY_MAX_BYTES) ||
        (entry->bitOffset != 0U))
    {
        return 0U;
    }

    return Xcp_Measurement_ReadMemory(entry->address,
                                      destination,
                                      (uint16_t)entry->size);
}

static void Xcp_HandleConnect(const uint8_t *data, uint8_t dlc)
{
    if (dlc < 2U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }
    if (data[1] != 0U)
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    memset(&g_xcp, 0, sizeof(g_xcp));
    g_xcp.connected = 1U;

    g_response[0] = XCP_PID_RES;
    g_response[1] = XCP_RESOURCE_DAQ;
    g_response[2] = XCP_COMM_MODE_OPTIONAL;
    g_response[3] = XCP_MAX_CTO;
    Xcp_WriteU16Le(&g_response[4], (uint16_t)XCP_MAX_DTO);
    g_response[6] = XCP_PROTOCOL_LAYER_VERSION;
    g_response[7] = XCP_TRANSPORT_LAYER_VERSION;
    Xcp_CanPort_SendResponse(g_response, 8U);
}

static void Xcp_HandleDisconnect(void)
{
    uint8_t wasConnected;

    wasConnected = g_xcp.connected;
    memset(&g_xcp, 0, sizeof(g_xcp));
    if (wasConnected != 0U)
    {
        Xcp_SendPositiveShort();
    }
}

static void Xcp_HandleGetStatus(void)
{
    g_response[0] = XCP_PID_RES;
    g_response[1] = (g_xcp.daqRunning != 0U) ? XCP_SESSION_DAQ_RUNNING : 0U;
    g_response[2] = 0U;
    g_response[3] = 0U;
    g_response[4] = 0U;
    g_response[5] = 0U;
    Xcp_CanPort_SendResponse(g_response, 6U);
}

static void Xcp_HandleGetCommModeInfo(void)
{
    g_response[0] = XCP_PID_RES;
    g_response[1] = 0U;
    g_response[2] = 0U;
    g_response[3] = 0U;
    g_response[4] = 0U;
    g_response[5] = 0U;
    g_response[6] = 0U;
    g_response[7] = 1U;
    Xcp_CanPort_SendResponse(g_response, 8U);
}

static void Xcp_HandleGetId(const uint8_t *data, uint8_t dlc)
{
    const char *idText;
    uint32_t idAddress;
    uint32_t idLength;

    if (dlc < 2U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }

    if (data[1] == 0U)
    {
        idText = XCP_DEVICE_ID;
        idAddress = XCP_ID_ASCII_ADDR;
    }
    else if (data[1] == 1U)
    {
        idText = XCP_CONFIG_ID;
        idAddress = XCP_ID_CONFIG_ADDR;
    }
    else
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    idLength = (uint32_t)strlen(idText);
    g_xcp.mta = idAddress;

    g_response[0] = XCP_PID_RES;
    g_response[1] = data[1];
    g_response[2] = 0U;
    g_response[3] = 0U;
    Xcp_WriteU32Le(&g_response[4], idLength);
    Xcp_CanPort_SendResponse(g_response, 8U);
}

static void Xcp_HandleSetMta(const uint8_t *data, uint8_t dlc)
{
    if (dlc < 8U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }

    g_xcp.mta = Xcp_ReadU32Le(&data[4]);
    Xcp_SendPositiveShort();
}

static void Xcp_HandleUpload(const uint8_t *data, uint8_t dlc)
{
    uint8_t size;

    if (dlc < 2U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }

    size = data[1];
    if ((size == 0U) || (size > (XCP_MAX_CTO - 1U)))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    if (Xcp_Measurement_ReadMemory(g_xcp.mta, &g_response[1], (uint16_t)size) == 0U)
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    g_xcp.mta += (uint32_t)size;
    g_response[0] = XCP_PID_RES;
    Xcp_CanPort_SendResponse(g_response, (uint8_t)(size + 1U));
}

static void Xcp_HandleShortUpload(const uint8_t *data, uint8_t dlc)
{
    uint8_t size;
    uint32_t address;

    if (dlc < 8U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }

    size = data[1];
    if ((size == 0U) || (size > (XCP_MAX_CTO - 1U)))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    address = Xcp_ReadU32Le(&data[4]);
    if (Xcp_Measurement_ReadMemory(address, &g_response[1], (uint16_t)size) == 0U)
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    g_response[0] = XCP_PID_RES;
    Xcp_CanPort_SendResponse(g_response, (uint8_t)(size + 1U));
}

static void Xcp_HandleBuildChecksum(const uint8_t *data, uint8_t dlc)
{
    uint32_t blockSize;
    uint32_t checksum;
    uint32_t i;
    uint8_t byteValue;

    if (dlc < 8U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }

    blockSize = Xcp_ReadU32Le(&data[4]);
    if (blockSize == 0U)
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    checksum = 0U;
    for (i = 0U; i < blockSize; i++)
    {
        if (Xcp_Measurement_ReadMemory(g_xcp.mta + i, &byteValue, 1U) == 0U)
        {
            Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
            return;
        }
        checksum += (uint32_t)byteValue;
    }

    g_response[0] = XCP_PID_RES;
    g_response[1] = XCP_BUILD_CHECKSUM_ADD;
    g_response[2] = 0U;
    g_response[3] = 0U;
    Xcp_WriteU32Le(&g_response[4], checksum);
    Xcp_CanPort_SendResponse(g_response, 8U);
}

static void Xcp_HandleDownload(const uint8_t *data, uint8_t dlc)
{
    uint8_t size;

    if (dlc < 2U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }

    size = data[1];
    if ((size == 0U) || (size > (XCP_MAX_CTO - 2U)) ||
        (dlc < (uint8_t)(size + 2U)))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    if (Xcp_Measurement_WriteMemory(g_xcp.mta, &data[2], (uint16_t)size) == 0U)
    {
        Xcp_SendNegative(XCP_ERR_ACCESS_DENIED);
        return;
    }

    g_xcp.mta += (uint32_t)size;
    Xcp_SendPositiveShort();
}

static void Xcp_HandleFreeDaq(void)
{
    uint8_t connected;

    connected = g_xcp.connected;
    memset(&g_xcp, 0, sizeof(g_xcp));
    g_xcp.connected = connected;
    Xcp_SendPositiveShort();
}

static void Xcp_HandleAllocDaq(const uint8_t *data, uint8_t dlc)
{
    uint16_t count;

    if (dlc < 4U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }
    if (Xcp_IsDaqActive() != 0U)
    {
        Xcp_SendNegative(XCP_ERR_DAQ_ACTIVE);
        return;
    }

    count = Xcp_ReadU16Le(&data[2]);
    if ((count == 0U) || (count > XCP_DAQ_LIST_MAX))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    g_xcp.daqAllocated = (uint8_t)count;
    Xcp_SendPositiveShort();
}

static void Xcp_HandleAllocOdt(const uint8_t *data, uint8_t dlc)
{
    uint16_t daq;
    uint8_t odtCount;

    if (dlc < 5U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }
    if (Xcp_IsDaqActive() != 0U)
    {
        Xcp_SendNegative(XCP_ERR_DAQ_ACTIVE);
        return;
    }

    daq = Xcp_ReadU16Le(&data[2]);
    odtCount = data[4];
    if ((daq >= XCP_DAQ_LIST_MAX) || (g_xcp.daqAllocated == 0U) ||
        (odtCount == 0U) || (odtCount > XCP_DAQ_ODT_MAX))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    g_xcp.daqOdtCount[daq] = odtCount;
    Xcp_SendPositiveShort();
}

static void Xcp_HandleAllocOdtEntry(const uint8_t *data, uint8_t dlc)
{
    uint16_t daq;
    uint8_t odt;
    uint8_t entryCount;

    if (dlc < 6U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }
    if (Xcp_IsDaqActive() != 0U)
    {
        Xcp_SendNegative(XCP_ERR_DAQ_ACTIVE);
        return;
    }

    daq = Xcp_ReadU16Le(&data[2]);
    odt = data[4];
    entryCount = data[5];
    if ((Xcp_ValidateDaqOdt(daq, odt) == 0U) ||
        (entryCount == 0U) || (entryCount > XCP_DAQ_ENTRY_MAX))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    g_xcp.daqEntryCount[daq][odt] = entryCount;
    memset(g_xcp.daqEntries[daq][odt], 0, sizeof(g_xcp.daqEntries[daq][odt]));
    Xcp_SendPositiveShort();
}

static void Xcp_HandleClearDaqList(const uint8_t *data, uint8_t dlc)
{
    uint16_t daq;
    uint8_t odt;

    if (dlc < 4U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }
    if (Xcp_IsDaqActive() != 0U)
    {
        Xcp_SendNegative(XCP_ERR_DAQ_ACTIVE);
        return;
    }

    daq = Xcp_ReadU16Le(&data[2]);
    if ((daq >= XCP_DAQ_LIST_MAX) || (g_xcp.daqAllocated == 0U))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    for (odt = 0U; odt < g_xcp.daqOdtCount[daq]; odt++)
    {
        g_xcp.daqEntryCount[daq][odt] = 0U;
        memset(g_xcp.daqEntries[daq][odt], 0,
               sizeof(g_xcp.daqEntries[daq][odt]));
    }

    Xcp_SendPositiveShort();
}

static void Xcp_HandleSetDaqPtr(const uint8_t *data, uint8_t dlc)
{
    uint16_t daq;
    uint8_t odt;
    uint8_t entry;

    if (dlc < 6U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }
    if (Xcp_IsDaqActive() != 0U)
    {
        Xcp_SendNegative(XCP_ERR_DAQ_ACTIVE);
        return;
    }

    daq = Xcp_ReadU16Le(&data[2]);
    odt = data[4];
    entry = data[5];
    if ((Xcp_ValidateDaqOdt(daq, odt) == 0U) ||
        (entry >= g_xcp.daqEntryCount[daq][odt]))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    g_xcp.daqPointerOdt = odt;
    g_xcp.daqPointerEntry = entry;
    Xcp_SendPositiveShort();
}

static void Xcp_HandleWriteDaq(const uint8_t *data, uint8_t dlc)
{
    uint16_t totalBytes;
    uint8_t i;
    Xcp_DaqEntry *entry;
    Xcp_DaqEntry oldEntry;
    uint8_t odt;
    uint8_t entryIndex;

    if (dlc < 8U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }
    if ((Xcp_IsDaqActive() != 0U) || (g_xcp.daqAllocated == 0U))
    {
        Xcp_SendNegative(XCP_ERR_DAQ_ACTIVE);
        return;
    }

    odt = g_xcp.daqPointerOdt;
    entryIndex = g_xcp.daqPointerEntry;
    if ((odt >= XCP_DAQ_ODT_MAX) || (entryIndex >= XCP_DAQ_ENTRY_MAX) ||
        (entryIndex >= g_xcp.daqEntryCount[0][odt]))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    if ((data[1] != 0U) || (data[2] == 0U) ||
        (data[2] > XCP_DAQ_ENTRY_MAX_BYTES))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    entry = &g_xcp.daqEntries[0][odt][entryIndex];
    oldEntry = *entry;
    entry->bitOffset = data[1];
    entry->size = data[2];
    entry->addressExt = data[3];
    entry->address = Xcp_ReadU32Le(&data[4]);

    totalBytes = 0U;
    for (i = 0U; i < g_xcp.daqEntryCount[0][odt]; i++)
    {
        totalBytes = (uint16_t)(totalBytes + g_xcp.daqEntries[0][odt][i].size);
    }
    if (totalBytes > XCP_DAQ_ENTRY_MAX_BYTES)
    {
        *entry = oldEntry;
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    if ((entryIndex + 1U) < g_xcp.daqEntryCount[0][odt])
    {
        g_xcp.daqPointerEntry++;
    }
    Xcp_SendPositiveShort();
}

static void Xcp_HandleSetDaqListMode(const uint8_t *data, uint8_t dlc)
{
    uint8_t mode;
    uint16_t daq;
    uint16_t eventChannel;
    uint8_t prescaler;
    uint8_t priority;

    if (dlc < 8U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }
    if (Xcp_IsDaqActive() != 0U)
    {
        Xcp_SendNegative(XCP_ERR_DAQ_ACTIVE);
        return;
    }

    mode = data[1];
    daq = Xcp_ReadU16Le(&data[2]);
    eventChannel = Xcp_ReadU16Le(&data[4]);
    prescaler = data[6];
    priority = data[7];

    if ((daq >= XCP_DAQ_LIST_MAX) || (daq >= g_xcp.daqAllocated) ||
        (eventChannel != XCP_DAQ_EVENT_ID) ||
        (prescaler != 1U) || (mode != 0U))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    g_xcp.daqMode[daq] = mode;
    g_xcp.daqEvent[daq] = eventChannel;
    g_xcp.daqPrescaler[daq] = prescaler;
    g_xcp.daqPriority[daq] = priority;
    Xcp_SendPositiveShort();
}

static void Xcp_HandleGetDaqListMode(const uint8_t *data, uint8_t dlc)
{
    uint16_t daq;

    if (dlc < 4U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }

    daq = Xcp_ReadU16Le(&data[2]);
    if ((daq >= XCP_DAQ_LIST_MAX) || (daq >= g_xcp.daqAllocated))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    g_response[0] = XCP_PID_RES;
    g_response[1] = g_xcp.daqMode[daq];
    g_response[2] = 0U;
    g_response[3] = 0U;
    Xcp_WriteU16Le(&g_response[4], g_xcp.daqEvent[daq]);
    g_response[6] = g_xcp.daqPrescaler[daq];
    g_response[7] = g_xcp.daqPriority[daq];
    Xcp_CanPort_SendResponse(g_response, 8U);
}

static void Xcp_HandleStartStopDaqList(const uint8_t *data, uint8_t dlc)
{
    uint8_t mode;
    uint16_t daq;

    if (dlc < 4U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }

    mode = data[1];
    daq = Xcp_ReadU16Le(&data[2]);
    if ((daq >= XCP_DAQ_LIST_MAX) || (daq >= g_xcp.daqAllocated))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    if (mode == 0U)
    {
        g_xcp.daqRunning = 0U;
    }
    else if (mode == 1U)
    {
        g_xcp.daqSelected[daq] = 1U;
        g_xcp.daqRunning = 1U;
        g_xcp.lastEventMs = g_xcp.timestampMs;
    }
    else if (mode == 2U)
    {
        g_xcp.daqSelected[daq] = 1U;
    }
    else
    {
        Xcp_SendNegative(XCP_ERR_MODE_NOT_VALID);
        return;
    }

    g_response[0] = XCP_PID_RES;
    g_response[1] = 0U;  /* first PID = absolute ODT number 0 */
    g_response[2] = 0U;
    g_response[3] = 0U;
    g_response[4] = 0U;
    g_response[5] = 0U;
    g_response[6] = 0U;
    g_response[7] = 0U;
    Xcp_CanPort_SendResponse(g_response, 8U);
}

static void Xcp_HandleStartStopSynch(const uint8_t *data, uint8_t dlc)
{
    uint8_t mode;

    if (dlc < 2U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }

    mode = data[1];
    if (mode == 0U)
    {
        g_xcp.daqRunning = 0U;
    }
    else if ((mode == 1U) || (mode == 3U))
    {
        if (g_xcp.daqSelected[0] == 0U)
        {
            g_xcp.daqSelected[0] = 1U;
        }
        g_xcp.daqRunning = 1U;
        g_xcp.lastEventMs = g_xcp.timestampMs;
    }
    else if (mode == 2U)
    {
        g_xcp.daqRunning = 0U;
    }
    else
    {
        Xcp_SendNegative(XCP_ERR_MODE_NOT_VALID);
        return;
    }

    Xcp_SendPositiveShort();
}

static void Xcp_HandleGetDaqProcessorInfo(void)
{
    g_response[0] = XCP_PID_RES;
    g_response[1] = 0x01U; /* dynamic DAQ configuration */
    Xcp_WriteU16Le(&g_response[2], (uint16_t)XCP_DAQ_LIST_MAX);
    Xcp_WriteU16Le(&g_response[4], 1U);
    g_response[6] = 0U;
    g_response[7] = XCP_DAQ_KEY_ABSOLUTE_ODT;
    Xcp_CanPort_SendResponse(g_response, 8U);
}

static void Xcp_HandleGetDaqResolutionInfo(void)
{
    g_response[0] = XCP_PID_RES;
    g_response[1] = 1U;
    g_response[2] = XCP_DAQ_ENTRY_MAX_BYTES;
    g_response[3] = 1U;
    g_response[4] = XCP_DAQ_ENTRY_MAX_BYTES;
    g_response[5] = 0U; /* no timestamp */
    g_response[6] = 0U;
    g_response[7] = 0U;
    Xcp_CanPort_SendResponse(g_response, 8U);
}

static void Xcp_HandleGetDaqListInfo(const uint8_t *data, uint8_t dlc)
{
    uint16_t daq;

    if (dlc < 4U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }
    daq = Xcp_ReadU16Le(&data[2]);
    if ((daq >= XCP_DAQ_LIST_MAX) || (daq >= g_xcp.daqAllocated))
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    g_response[0] = XCP_PID_RES;
    g_response[1] = XCP_DAQ_LIST_PROPERTY_DAQ;
    g_response[2] = g_xcp.daqOdtCount[daq];
    g_response[3] = XCP_DAQ_ENTRY_MAX;
    g_response[4] = 0U;
    g_response[5] = 0U;
    g_response[6] = 0U;
    g_response[7] = 0U;
    Xcp_CanPort_SendResponse(g_response, 8U);
}

static void Xcp_HandleGetDaqEventInfo(const uint8_t *data, uint8_t dlc)
{
    uint16_t eventChannel;

    if (dlc < 4U)
    {
        Xcp_SendNegative(XCP_ERR_CMD_SYNTAX);
        return;
    }
    eventChannel = Xcp_ReadU16Le(&data[2]);
    if (eventChannel != XCP_DAQ_EVENT_ID)
    {
        Xcp_SendNegative(XCP_ERR_OUT_OF_RANGE);
        return;
    }

    g_response[0] = XCP_PID_RES;
    g_response[1] = XCP_DAQ_EVENT_PROP_DAQ;
    g_response[2] = (uint8_t)XCP_DAQ_LIST_MAX;
    g_response[3] = 0U;  /* no event name is transferred in this teaching build */
    g_response[4] = (uint8_t)XCP_DAQ_EVENT_CYCLE_MS;
    g_response[5] = 6U;  /* event time unit: 1 ms */
    g_response[6] = 0U;
    Xcp_CanPort_SendResponse(g_response, 7U);
}

static void Xcp_HandleGetDaqClock(void)
{
    g_response[0] = XCP_PID_RES;
    g_response[1] = 0U;
    g_response[2] = 0U;
    g_response[3] = 0U;
    Xcp_WriteU32Le(&g_response[4], g_xcp.timestampMs);
    Xcp_CanPort_SendResponse(g_response, 8U);
}

static void Xcp_SendDaqEvent(uint8_t eventId)
{
    uint8_t odt;
    uint8_t entry;
    uint8_t offset;
    uint8_t dto[XCP_MAX_DTO];

    if ((g_xcp.connected == 0U) || (g_xcp.daqRunning == 0U) ||
        (eventId != XCP_DAQ_EVENT_ID) || (g_xcp.daqAllocated == 0U))
    {
        return;
    }

    for (odt = 0U; odt < g_xcp.daqOdtCount[0]; odt++)
    {
        if (g_xcp.daqEntryCount[0][odt] == 0U)
        {
            continue;
        }

        memset(dto, 0, sizeof(dto));
        dto[0] = odt; /* absolute ODT number serves as CAN DTO PID */
        offset = 1U;

        for (entry = 0U; entry < g_xcp.daqEntryCount[0][odt]; entry++)
        {
            const Xcp_DaqEntry *item = &g_xcp.daqEntries[0][odt][entry];
            if ((uint16_t)offset + (uint16_t)item->size > XCP_MAX_DTO)
            {
                break;
            }
            if (Xcp_ReadDaqPayload(item, &dto[offset]) == 0U)
            {
                memset(&dto[offset], 0, item->size);
            }
            offset = (uint8_t)(offset + item->size);
        }

        Xcp_CanPort_SendDto(dto, XCP_MAX_DTO);
    }
}

void Xcp_Init(void)
{
    memset(&g_xcp, 0, sizeof(g_xcp));
    memset(g_response, 0, sizeof(g_response));
}

void Xcp_OnCtoFrame(const uint8_t *data, uint8_t dlc)
{
    uint8_t command;

    if ((data == 0) || (dlc == 0U))
    {
        return;
    }

    command = data[0];
    if ((g_xcp.connected == 0U) && (command != XCP_CMD_CONNECT))
    {
        Xcp_SendNegative(XCP_ERR_ACCESS_DENIED);
        return;
    }

    switch (command)
    {
    case XCP_CMD_CONNECT:
        Xcp_HandleConnect(data, dlc);
        break;

    case XCP_CMD_DISCONNECT:
        Xcp_HandleDisconnect();
        break;

    case XCP_CMD_GET_STATUS:
        Xcp_HandleGetStatus();
        break;

    case XCP_CMD_SYNCH:
        Xcp_SendPositiveShort();
        break;

    case XCP_CMD_GET_COMM_MODE_INFO:
        Xcp_HandleGetCommModeInfo();
        break;

    case XCP_CMD_GET_ID:
        Xcp_HandleGetId(data, dlc);
        break;

    case XCP_CMD_SET_REQUEST:
        Xcp_SendPositiveShort();
        break;

    case XCP_CMD_GET_SEED:
        g_response[0] = XCP_PID_RES;
        g_response[1] = 0U;
        Xcp_CanPort_SendResponse(g_response, 2U);
        break;

    case XCP_CMD_UNLOCK:
        Xcp_SendPositiveShort();
        break;

    case XCP_CMD_SET_MTA:
        Xcp_HandleSetMta(data, dlc);
        break;

    case XCP_CMD_UPLOAD:
        Xcp_HandleUpload(data, dlc);
        break;

    case XCP_CMD_SHORT_UPLOAD:
        Xcp_HandleShortUpload(data, dlc);
        break;

    case XCP_CMD_BUILD_CHECKSUM:
        Xcp_HandleBuildChecksum(data, dlc);
        break;

    case XCP_CMD_DOWNLOAD:
        Xcp_HandleDownload(data, dlc);
        break;

    case XCP_CMD_FREE_DAQ:
        Xcp_HandleFreeDaq();
        break;

    case XCP_CMD_ALLOC_DAQ:
        Xcp_HandleAllocDaq(data, dlc);
        break;

    case XCP_CMD_ALLOC_ODT:
        Xcp_HandleAllocOdt(data, dlc);
        break;

    case XCP_CMD_ALLOC_ODT_ENTRY:
        Xcp_HandleAllocOdtEntry(data, dlc);
        break;

    case XCP_CMD_CLEAR_DAQ_LIST:
        Xcp_HandleClearDaqList(data, dlc);
        break;

    case XCP_CMD_SET_DAQ_PTR:
        Xcp_HandleSetDaqPtr(data, dlc);
        break;

    case XCP_CMD_WRITE_DAQ:
        Xcp_HandleWriteDaq(data, dlc);
        break;

    case XCP_CMD_SET_DAQ_LIST_MODE:
        Xcp_HandleSetDaqListMode(data, dlc);
        break;

    case XCP_CMD_GET_DAQ_LIST_MODE:
        Xcp_HandleGetDaqListMode(data, dlc);
        break;

    case XCP_CMD_START_STOP_DAQ_LIST:
        Xcp_HandleStartStopDaqList(data, dlc);
        break;

    case XCP_CMD_START_STOP_SYNCH:
        Xcp_HandleStartStopSynch(data, dlc);
        break;

    case XCP_CMD_GET_DAQ_PROCESSOR_INFO:
        Xcp_HandleGetDaqProcessorInfo();
        break;

    case XCP_CMD_GET_DAQ_RESOLUTION_INFO:
        Xcp_HandleGetDaqResolutionInfo();
        break;

    case XCP_CMD_GET_DAQ_LIST_INFO:
        Xcp_HandleGetDaqListInfo(data, dlc);
        break;

    case XCP_CMD_GET_DAQ_EVENT_INFO:
        Xcp_HandleGetDaqEventInfo(data, dlc);
        break;

    case XCP_CMD_GET_DAQ_CLOCK:
        Xcp_HandleGetDaqClock();
        break;

    default:
        Xcp_SendNegative(XCP_ERR_CMD_UNKNOWN);
        break;
    }
}

void Xcp_MainFunction(uint32_t timestamp_ms)
{
    g_xcp.timestampMs = timestamp_ms;

    if ((g_xcp.connected != 0U) && (g_xcp.daqRunning != 0U))
    {
        if ((timestamp_ms - g_xcp.lastEventMs) >= XCP_DAQ_EVENT_CYCLE_MS)
        {
            g_xcp.lastEventMs = timestamp_ms;
            Xcp_SendDaqEvent(XCP_DAQ_EVENT_ID);
        }
    }
}

uint8_t Xcp_IsConnected(void)
{
    return g_xcp.connected;
}

uint8_t Xcp_IsDaqRunning(void)
{
    return g_xcp.daqRunning;
}
