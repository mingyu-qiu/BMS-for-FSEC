#include "xcp_measurement.h"
#include "xcp_config.h"
#include <string.h>

/*
 * Layout check: the demo A2L addresses assume this structure has no hidden
 * padding between the fields listed in xcp_measurement.h.
 */
typedef char XcpMeasurementSnapshotSizeCheck[
    (sizeof(Xcp_MeasurementSnapshot) == XCP_MEAS_SIZE_BYTES) ? 1 : -1
];
typedef char XcpCalibrationDataSizeCheck[
    (sizeof(Xcp_CalibrationData) == XCP_CAL_SIZE_BYTES) ? 1 : -1
];

static Xcp_MeasurementSnapshot g_xcpSnapshot =
{
    388500U,   /* packVoltage_mV */
    0,         /* packCurrent_mA */
    500U,      /* packSocPermille = 50.0 % */
    3700U,     /* cellVoltMax_mV */
    3700U,     /* cellVoltMin_mV */
    1000U,     /* derateFactorPermille = 1.0 */
    0U,        /* faultDebounceTicks */
    3U,        /* bmsState: Standby */
    0U,        /* faultLevel: no fault */
    1U         /* heartbeat */
};

static Xcp_CalibrationData g_xcpCalibration =
{
    4300U,     /* cellVoltHighL3_mV */
    2700U,     /* cellVoltLowL3_mV */
    60U,       /* cellTempHighL3_C */
    500U,      /* derateL2Permille */
    170000     /* chgCurrentL3_mA */
};

Xcp_MeasurementSnapshot *Xcp_Measurement_GetSnapshot(void)
{
    return &g_xcpSnapshot;
}

Xcp_CalibrationData *Xcp_Calibration_GetData(void)
{
    return &g_xcpCalibration;
}

static uint8_t Xcp_CopyStringMemory(uint32_t address,
                                    uint32_t baseAddress,
                                    const char *text,
                                    uint8_t *data,
                                    uint16_t length)
{
    uint32_t offset;
    uint32_t textLength;

    textLength = (uint32_t)strlen(text);
    if (address < baseAddress)
    {
        return 0U;
    }

    offset = address - baseAddress;
    if ((offset >= textLength) || ((offset + (uint32_t)length) > textLength))
    {
        return 0U;
    }

    memcpy(data, &text[offset], (size_t)length);
    return 1U;
}

uint8_t Xcp_Measurement_ReadMemory(uint32_t address,
                                   uint8_t *data,
                                   uint16_t length)
{
    uint32_t offset;

    if ((data == 0) || (length == 0U))
    {
        return 0U;
    }

    if ((address >= XCP_MEAS_BASE_ADDR) &&
        (address < (XCP_MEAS_BASE_ADDR + XCP_MEAS_SIZE_BYTES)))
    {
        offset = address - XCP_MEAS_BASE_ADDR;
        if ((offset + (uint32_t)length) > XCP_MEAS_SIZE_BYTES)
        {
            return 0U;
        }

        memcpy(data, ((const uint8_t *)&g_xcpSnapshot) + offset, (size_t)length);
        return 1U;
    }

    if ((address >= XCP_CAL_BASE_ADDR) &&
        (address < (XCP_CAL_BASE_ADDR + XCP_CAL_SIZE_BYTES)))
    {
        offset = address - XCP_CAL_BASE_ADDR;
        if ((offset + (uint32_t)length) > XCP_CAL_SIZE_BYTES)
        {
            return 0U;
        }

        memcpy(data, ((const uint8_t *)&g_xcpCalibration) + offset, (size_t)length);
        return 1U;
    }

    if (Xcp_CopyStringMemory(address, XCP_ID_ASCII_ADDR,
                             XCP_DEVICE_ID, data, length) != 0U)
    {
        return 1U;
    }

    if (Xcp_CopyStringMemory(address, XCP_ID_CONFIG_ADDR,
                             XCP_CONFIG_ID, data, length) != 0U)
    {
        return 1U;
    }

    return 0U;
}

uint8_t Xcp_Measurement_WriteMemory(uint32_t address,
                                    const uint8_t *data,
                                    uint16_t length)
{
    uint32_t offset;

    if ((data == 0) || (length == 0U))
    {
        return 0U;
    }

    if ((address < XCP_CAL_BASE_ADDR) ||
        (address >= (XCP_CAL_BASE_ADDR + XCP_CAL_SIZE_BYTES)))
    {
        return 0U;
    }

    offset = address - XCP_CAL_BASE_ADDR;
    if ((offset + (uint32_t)length) > XCP_CAL_SIZE_BYTES)
    {
        return 0U;
    }

    memcpy(((uint8_t *)&g_xcpCalibration) + offset, data, (size_t)length);
    return 1U;
}

/*
 * Host simulator helper only. On the STM32 target the application updates
 * Xcp_Measurement_GetSnapshot() with real BMS values.
 */
void Xcp_Measurement_DemoTick(uint32_t timestamp_ms)
{
    uint32_t step;

    step = timestamp_ms / XCP_DAQ_EVENT_CYCLE_MS;
    g_xcpSnapshot.heartbeat++;
    g_xcpSnapshot.packVoltage_mV = 388500U + ((step % 10U) * 100U);
    g_xcpSnapshot.packCurrent_mA = (int32_t)((step % 11U) * 1000U);
}
