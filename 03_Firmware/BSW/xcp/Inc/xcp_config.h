#ifndef XCP_CONFIG_H
#define XCP_CONFIG_H

/*
 * Minimal XCP on Classic CAN configuration for the FSEC BMS teaching project.
 *
 * CAN IDs:
 *   Master -> Slave CTO : 0x600
 *   Slave -> Master RES : 0x601
 *   Slave -> Master DAQ : 0x601 (shared with RES, XCP on CAN style)
 */
#define XCP_CRO_CAN_ID                 0x600U
#define XCP_RES_CAN_ID                 0x601U
#define XCP_DAQ_CAN_ID                 XCP_RES_CAN_ID
#define XCP_CAN_USE_EXTENDED_ID        0U

#define XCP_MAX_CTO                    8U
#define XCP_MAX_DTO                    8U

/* One DAQ list with five ODTs: enough for the ten demo measurements. */
#define XCP_DAQ_LIST_MAX               1U
#define XCP_DAQ_ODT_MAX                5U
#define XCP_DAQ_ENTRY_MAX              7U
#define XCP_DAQ_ENTRY_MAX_BYTES        7U

/* One measurement event channel, triggered every 100 ms. */
#define XCP_DAQ_EVENT_ID               0U
#define XCP_DAQ_EVENT_CYCLE_MS         100U

/*
 * Virtual measurement addresses used by the minimal XCP slave.
 * The A2L file uses the same addresses.
 */
#define XCP_MEAS_BASE_ADDR             0x20001000U
#define XCP_MEAS_SIZE_BYTES            24U
#define XCP_CAL_BASE_ADDR              0x20001040U
#define XCP_CAL_SIZE_BYTES             12U
#define XCP_ID_ASCII_ADDR              0x20002000U
#define XCP_ID_CONFIG_ADDR             0x20002020U

#define XCP_DEVICE_ID                  "FSEC_BMS_XCP_V1"
#define XCP_CONFIG_ID                  "FSEC_BMS_XCP;CAN;500000"

/* Reported in CONNECT response. */
#define XCP_PROTOCOL_LAYER_VERSION     0x01U
#define XCP_TRANSPORT_LAYER_VERSION    0x01U

#endif /* XCP_CONFIG_H */
