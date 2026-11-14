package com.sentinel.model;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class SecurityEventTest {

    private static final Instant NOW = Instant.parse("2026-11-14T12:00:00Z");

    private static SecurityEvent eventWithIp(String ip) {
        return new SecurityEvent(ip, EventType.LOGIN_FAILED, "admin", NOW, "bad password");
    }

    private static SecurityEvent eventWithDetails(String details) {
        return new SecurityEvent("10.0.0.1", EventType.LOGIN_FAILED, "admin", NOW, details);
    }

    @Test
    void validEventKeepsItsFields() {
        SecurityEvent e = eventWithIp("192.168.1.45");
        assertEquals("192.168.1.45", e.getSourceIp());
        assertEquals(EventType.LOGIN_FAILED, e.getEventType());
        assertEquals("admin", e.getUsername());
        assertEquals(NOW, e.getEventTime());
        assertEquals("bad password", e.getDetails());
    }

    @ParameterizedTest
    @ValueSource(strings = {"0.0.0.0", "192.168.1.45", "255.255.255.255"})
    void acceptsValidIps(String ip) {
        assertEquals(ip, eventWithIp(ip).getSourceIp());
    }

    @ParameterizedTest
    @ValueSource(strings = {"", "1.2.3", "1.2.3.4.5", "256.0.0.1", "-1.0.0.1", "abc.def.ghi.jkl"})
    void rejectsInvalidIps(String ip) {
        assertThrows(IllegalArgumentException.class, () -> eventWithIp(ip));
    }

    @Test
    void rejectsNullIp() {
        assertThrows(IllegalArgumentException.class, () -> eventWithIp(null));
    }

    @Test
    void acceptsDetailsAtMaximumLength() {
        assertEquals(500, eventWithDetails("x".repeat(500)).getDetails().length());
    }

    @Test
    void rejectsDetailsOverMaximumLength() {
        assertThrows(IllegalArgumentException.class, () -> eventWithDetails("x".repeat(501)));
    }

    @Test
    void rejectsNullEventType() {
        assertThrows(IllegalArgumentException.class,
                () -> new SecurityEvent("10.0.0.1", null, "admin", NOW, "x"));
    }

    @Test
    void rejectsNullEventTime() {
        assertThrows(IllegalArgumentException.class,
                () -> new SecurityEvent("10.0.0.1", EventType.LOGIN_FAILED, "admin", null, "x"));
    }
}