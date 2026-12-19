SHELL := cmd.exe
CC = gcc
RM = del /Q
CFLAGS = -std=c99 -Wall -Wextra -O0 -g
INCLUDE = -I../../BSW/xcp/Inc
SOURCES = xcp_host_sim.c \
          ../../BSW/xcp/Src/xcp_core.c \
          ../../BSW/xcp/Src/xcp_can_port.c \
          ../../BSW/xcp/Src/xcp_measurement.c
TARGET = xcp_host_sim.exe

.PHONY: all test clean

all: $(TARGET)

$(TARGET): $(SOURCES)
	$(CC) $(CFLAGS) $(INCLUDE) -o $(TARGET) $(SOURCES)

test: $(TARGET)
	python xcp_test_master.py

clean:
	-$(RM) $(TARGET) xcp_host_sim.o
