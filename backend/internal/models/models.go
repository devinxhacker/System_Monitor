package models

import (
	"time"
)

// TelemetryData represents a single telemetry reading from a device
type TelemetryData struct {
	ID        int64     `json:"id,omitempty"`
	DeviceID  string    `json:"device_id"`
	Timestamp time.Time `json:"timestamp"`
	CPU       CPUMetrics    `json:"cpu"`
	Memory    MemoryMetrics `json:"memory"`
	Disk      DiskMetrics   `json:"disk"`
	Network   NetworkMetrics `json:"network"`
	System    SystemMetrics  `json:"system"`
	CreatedAt time.Time `json:"created_at,omitempty"`
}

type CPUMetrics struct {
	UsagePercent float64   `json:"usage_percent"`
	Temperature  float64   `json:"temperature"`
	Cores        int       `json:"cores"`
	PerCoreUsage []float64 `json:"per_core_usage"`
}

type MemoryMetrics struct {
	TotalBytes     uint64  `json:"total_bytes"`
	UsedBytes      uint64  `json:"used_bytes"`
	AvailableBytes uint64  `json:"available_bytes"`
	UsagePercent   float64 `json:"usage_percent"`
}

type DiskMetrics struct {
	TotalBytes     uint64  `json:"total_bytes"`
	UsedBytes      uint64  `json:"used_bytes"`
	AvailableBytes uint64  `json:"available_bytes"`
	UsagePercent   float64 `json:"usage_percent"`
	ReadBytes      uint64  `json:"read_bytes"`
	WriteBytes     uint64  `json:"write_bytes"`
}

type NetworkMetrics struct {
	BytesSent       uint64 `json:"bytes_sent"`
	BytesReceived   uint64 `json:"bytes_received"`
	PacketsSent     uint64 `json:"packets_sent"`
	PacketsReceived uint64 `json:"packets_received"`
}

type SystemMetrics struct {
	UptimeSeconds    float64 `json:"uptime_seconds"`
	ProcessCount     int     `json:"process_count"`
	LoadAverage1Min  float64 `json:"load_average_1min"`
	LoadAverage5Min  float64 `json:"load_average_5min"`
	LoadAverage15Min float64 `json:"load_average_15min"`
}

// Device represents a registered IoT device
type Device struct {
	ID            string    `json:"id"`
	Name          string    `json:"name"`
	Type          string    `json:"type"`
	Status        string    `json:"status"` // online, offline, maintenance
	FirmwareVer   string    `json:"firmware_version"`
	LastSeen      time.Time `json:"last_seen"`
	CreatedAt     time.Time `json:"created_at"`
	UpdatedAt     time.Time `json:"updated_at"`
	Metadata      map[string]interface{} `json:"metadata,omitempty"`
}

// AggregatedTelemetry represents aggregated metrics over a time period
type AggregatedTelemetry struct {
	DeviceID    string    `json:"device_id"`
	StartTime   time.Time `json:"start_time"`
	EndTime     time.Time `json:"end_time"`
	Interval    string    `json:"interval"` // 1m, 5m, 1h, 1d
	DataPoints  int       `json:"data_points"`
	CPUAvg      float64   `json:"cpu_avg"`
	CPUMax      float64   `json:"cpu_max"`
	CPUMin      float64   `json:"cpu_min"`
	MemoryAvg   float64   `json:"memory_avg"`
	MemoryMax   float64   `json:"memory_max"`
	DiskAvg     float64   `json:"disk_avg"`
	LoadAvg     float64   `json:"load_avg"`
}

// TelemetryBatch represents a batch of telemetry data for bulk processing
type TelemetryBatch struct {
	Data      []TelemetryData `json:"data"`
	BatchID   string          `json:"batch_id,omitempty"`
	Timestamp time.Time       `json:"timestamp,omitempty"`
}

// APIResponse represents a standard API response
type APIResponse struct {
	Success bool        `json:"success"`
	Data    interface{} `json:"data,omitempty"`
	Error   string      `json:"error,omitempty"`
	Meta    *MetaInfo   `json:"meta,omitempty"`
}

type MetaInfo struct {
	Page       int   `json:"page,omitempty"`
	PerPage    int   `json:"per_page,omitempty"`
	Total      int64 `json:"total,omitempty"`
	TotalPages int   `json:"total_pages,omitempty"`
}
