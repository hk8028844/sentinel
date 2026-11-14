package com.sentinel.model;

import java.time.Instant;

/**
 * One security-relevant thing that happened, for example a failed SSH login.
 * Immutable: once created, it can never change.
 */
public final class SecurityEvent {

    /** Maximum number of characters allowed in the details text. */
    public static final int MAX_DETAILS_LENGTH = 500;

    private final String sourceIp;
    private final EventType eventType;
    private final String username;
    private final Instant eventTime;
    private final String details;

    /**
     * Creates a security event.
     *
     * @param sourceIp  IPv4 address in dotted form, e.g. "192.168.1.45"
     * @param eventType what kind of event this is; must not be null
     * @param username  account involved; must not be null (may be empty)
     * @param eventTime when it happened; must not be null
     * @param details   free-text description; not null, at most MAX_DETAILS_LENGTH characters
     * @throws IllegalArgumentException if any precondition above is violated
     */
    public SecurityEvent(String sourceIp, EventType eventType, String username,
                         Instant eventTime, String details) {
        if (!isValidIpv4(sourceIp)) {
            throw new IllegalArgumentException("Invalid IPv4 address: " + sourceIp);
        }
        if (eventType == null) {
            throw new IllegalArgumentException("eventType must not be null");
        }
        if (username == null) {
            throw new IllegalArgumentException("username must not be null");
        }
        if (eventTime == null) {
            throw new IllegalArgumentException("eventTime must not be null");
        }
        if (details == null || details.length() > MAX_DETAILS_LENGTH) {
            throw new IllegalArgumentException(
                    "details must be non-null and at most " + MAX_DETAILS_LENGTH + " characters");
        }
        this.sourceIp = sourceIp;
        this.eventType = eventType;
        this.username = username;
        this.eventTime = eventTime;
        this.details = details;
    }

    public String getSourceIp() { return sourceIp; }
    public EventType getEventType() { return eventType; }
    public String getUsername() { return username; }
    public Instant getEventTime() { return eventTime; }
    public String getDetails() { return details; }

    private static boolean isValidIpv4(String ip) {
        if (ip == null) {
            return false;
        }
        String[] parts = ip.split("\\.", -1);
        if (parts.length != 4) {
            return false;
        }
        for (String part : parts) {
            if (part.isEmpty() || part.length() > 3) {
                return false;
            }
            for (char c : part.toCharArray()) {
                if (c < '0' || c > '9') {
                    return false;
                }
            }
            if (Integer.parseInt(part) > 255) {
                return false;
            }
        }
        return true;
    }
}