#ifndef XCP_MEASUREMENT_H
#define XCP_MEASUREMENT_H

#include <stdint.h>

/*
 * Fixed 24-byte layout used by the demo A2L file:
 *   0x00 PackVoltage_mV       ULONG
 *   0x04 PackCurrent_mA       SLONG
 *   0x08 PackSOC_Permille     UWORD
 *   0x0A CellVoltMax_mV       UWORD
 *   0x0C CellVoltMin_mV       UWORD
 *   0x0E DerateFactor_Permille UWORD
 *   0x10 FaultDebounceTicks   UWORD
 *   0x12 BmsState             UBYTE
 *   0x13 FaultLevel           UBYTE
 *   0x14 Heartbeat            ULONG
 */
typedef struct
{
    uint32_t packVoltage_mV;
    int32_t  packCurrent_mA;
    uint16_t packSocPermille;
    uint16_t cellVoltMax_mV;
    uint16_t cellVoltMin_mV;
    uint16_t derateFactorPermille;
    uint16_t faultDebounceTicks;
    uint8_t  bmsState;
    uint8_t  faultLevel;
    uint32_t heartbeat;
} Xcp_MeasurementSnapshot;

typedef struct
{
    uint16_t cellVoltHighL3_mV;
    uint16_t cellVoltLowL3_mV;
    uint16_t cellTempHighL3_C;
    uint16_t derateL2Permille;
    int32_t chgCurrentL3_mA;
} Xcp_CalibrationData;

Xcp_MeasurementSnapshot *Xcp_Measurement_GetSnapshot(void);
Xcp_CalibrationData *Xcp_Calibration_GetData(void);
uint8_t Xcp_Measurement_ReadMemory(uint32_t address, uint8_t *data, uint16_t length);
uint8_t Xcp_Measurement_WriteMemory(uint32_t address, const uint8_t *data, uint16_t length);
void Xcp_Measurement_DemoTick(uint32_t timestamp_ms);

#endif /* XCP_MEASUREMENT_H */
