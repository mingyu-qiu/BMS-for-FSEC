#ifndef XCP_H
#define XCP_H

#include <stdint.h>
#include "xcp_config.h"
#include "xcp_measurement.h"

/* XCP packet identifiers returned by the slave. */
#define XCP_PID_RES                    0xFFU
#define XCP_PID_ERR                    0xFEU

/* XCP command codes used by this minimal implementation. */
#define XCP_CMD_CONNECT                0xFFU
#define XCP_CMD_DISCONNECT             0xFEU
#define XCP_CMD_GET_STATUS             0xFDU
#define XCP_CMD_SYNCH                  0xFCU
#define XCP_CMD_GET_COMM_MODE_INFO     0xFBU
#define XCP_CMD_GET_ID                 0xFAU
#define XCP_CMD_SET_REQUEST            0xF9U
#define XCP_CMD_GET_SEED               0xF8U
#define XCP_CMD_UNLOCK                 0xF7U
#define XCP_CMD_SET_MTA                0xF6U
#define XCP_CMD_UPLOAD                 0xF5U
#define XCP_CMD_SHORT_UPLOAD           0xF4U
#define XCP_CMD_BUILD_CHECKSUM         0xF3U
#define XCP_CMD_DOWNLOAD               0xF0U
#define XCP_CMD_CLEAR_DAQ_LIST         0xE3U
#define XCP_CMD_SET_DAQ_PTR            0xE2U
#define XCP_CMD_WRITE_DAQ              0xE1U
#define XCP_CMD_SET_DAQ_LIST_MODE      0xE0U
#define XCP_CMD_GET_DAQ_LIST_MODE      0xDFU
#define XCP_CMD_START_STOP_DAQ_LIST    0xDEU
#define XCP_CMD_START_STOP_SYNCH       0xDDU
#define XCP_CMD_GET_DAQ_CLOCK          0xDCU
#define XCP_CMD_GET_DAQ_PROCESSOR_INFO 0xDAU
#define XCP_CMD_GET_DAQ_RESOLUTION_INFO 0xD9U
#define XCP_CMD_GET_DAQ_LIST_INFO      0xD8U
#define XCP_CMD_GET_DAQ_EVENT_INFO     0xD7U
#define XCP_CMD_FREE_DAQ               0xD6U
#define XCP_CMD_ALLOC_DAQ              0xD5U
#define XCP_CMD_ALLOC_ODT              0xD4U
#define XCP_CMD_ALLOC_ODT_ENTRY        0xD3U

/* XCP error codes used by this minimal implementation. */
#define XCP_ERR_CMD_BUSY               0x10U
#define XCP_ERR_DAQ_ACTIVE             0x11U
#define XCP_ERR_CMD_UNKNOWN            0x20U
#define XCP_ERR_CMD_SYNTAX             0x21U
#define XCP_ERR_OUT_OF_RANGE           0x22U
#define XCP_ERR_WRITE_PROTECTED        0x23U
#define XCP_ERR_ACCESS_DENIED          0x24U
#define XCP_ERR_MODE_NOT_VALID         0x27U
#define XCP_ERR_DAQ_CONFIG             0x2AU

/* CAN transmit hook supplied by the host simulator or STM32 BSP. */
typedef void (*Xcp_CanTxHook)(uint32_t can_id, const uint8_t *data, uint8_t dlc);

void Xcp_Init(void);
void Xcp_CanPort_Init(Xcp_CanTxHook tx_hook);
void Xcp_OnCanRxFrame(uint32_t can_id, const uint8_t *data, uint8_t dlc);
void Xcp_OnCtoFrame(const uint8_t *data, uint8_t dlc);
void Xcp_MainFunction(uint32_t timestamp_ms);

/* Internal transport calls implemented by xcp_can_port.c. */
void Xcp_CanPort_SendResponse(const uint8_t *data, uint8_t len);
void Xcp_CanPort_SendDto(const uint8_t *data, uint8_t len);

uint8_t Xcp_IsConnected(void);
uint8_t Xcp_IsDaqRunning(void);

#endif /* XCP_H */
