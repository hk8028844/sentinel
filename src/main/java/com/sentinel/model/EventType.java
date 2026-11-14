package com.sentinel.model;

/** The kinds of security events Sentinel can receive. */
public enum EventType {
    LOGIN_FAILED,
    LOGIN_SUCCESS,
    PORT_SCAN,
    FILE_ACCESS
}