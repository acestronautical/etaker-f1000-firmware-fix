typedef unsigned int uint32;
typedef unsigned short uint16;
typedef unsigned char uint8;

#ifndef DIAGNOSTIC_VERSION
#define DIAGNOSTIC_VERSION 2
#endif

static __attribute__((always_inline)) inline char *hex_word(char *cursor, uint32 value, int width) {
    *cursor++ = ':';
    for (int shift = width * 8 - 4; shift >= 0; shift -= 4) {
        uint32 digit = (value >> shift) & 15;
        *cursor++ = (char)(digit < 10 ? '0' + digit : 'a' + digit - 10);
    }
    return cursor;
}

uint32 diagnostic_report(void) {
#if DIAGNOSTIC_VERSION == 4
    if (*(volatile uint8 *)0x2000692d == 1) {
        return 0;
    }
    uint8 frame[253];
    char *buffer = (char *)frame + 10;
#else
    char buffer[242];
#endif
    buffer[0] = 'D';
    buffer[1] = '0' + DIAGNOSTIC_VERSION;
    char *cursor = buffer + 2;
    cursor = hex_word(cursor, *(volatile uint32 *)0x200030a0, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x200031c0, 4);
    cursor = hex_word(cursor, *(volatile uint8 *)0x20004578, 1);
    cursor = hex_word(cursor, *(volatile uint8 *)0x20004598, 1);
    cursor = hex_word(cursor, *(volatile uint16 *)0x20004698, 2);
    cursor = hex_word(cursor, *(volatile uint16 *)0x2000469a, 2);
    cursor = hex_word(cursor, *(volatile uint16 *)0x200046a0, 2);
    cursor = hex_word(cursor, *(volatile uint16 *)0x200046a2, 2);
    cursor = hex_word(cursor, *(volatile uint16 *)0x200046a4, 2);
    cursor = hex_word(cursor, *(volatile uint16 *)0x200069ec, 2);
    cursor = hex_word(cursor, *(volatile uint16 *)0x20002808, 2);
    cursor = hex_word(cursor, *(volatile uint32 *)0x2000455c, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x20004680, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x20003170, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x20003194, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x20003174, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x20003198, 4);
    cursor = hex_word(cursor, *(volatile uint8 *)0x20003148, 1);
    cursor = hex_word(cursor, *(volatile uint8 *)0x2000314c, 1);
    cursor = hex_word(cursor, *(volatile uint32 *)0x20003154, 4);
    cursor = hex_word(cursor, *(volatile uint16 *)0x200069fa, 2);
    cursor = hex_word(cursor, *(volatile uint32 *)0x20004524, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x20004528, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x20004554, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x20004558, 4);
    cursor = hex_word(cursor, *(volatile uint8 *)0x20002806, 1);
    cursor = hex_word(cursor, *(volatile uint16 *)0x2000280a, 2);
    cursor = hex_word(cursor, *(volatile uint32 *)0x200044c4, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x200044cc, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x200044d4, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x200044e0, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x200044e4, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x200044e8, 4);
    cursor = hex_word(cursor, *(volatile uint32 *)0x200030a0, 4);
#if DIAGNOSTIC_VERSION == 4
    frame[0] = 0x55;
    frame[1] = 0xaa;
    frame[2] = 3;
    frame[3] = 7;
    frame[4] = 0;
    frame[5] = 246;
    frame[6] = 130;
    frame[7] = 3;
    frame[8] = 0;
    frame[9] = (uint8)(cursor - buffer);
    uint8 checksum = 0;
    for (uint32 index = 0; index < sizeof(frame) - 1; ++index) {
        checksum = (uint8)(checksum + frame[index]);
    }
    frame[sizeof(frame) - 1] = checksum;
    return ((uint32 (*)(const uint8 *, uint16))0x08018611)(frame, sizeof(frame));
#else
    return ((uint32 (*)(uint32, const char *, uint32))0x0801a349)(130, buffer, (uint32)(cursor - buffer));
#endif
}