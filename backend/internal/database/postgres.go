package database

import (
	"context"
	"encoding/json"
	"fmt"
	"time"

	"sysmonitor-backend/internal/models"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
	log "github.com/sirupsen/logrus"
)

type PostgresDB struct {
	pool *pgxpool.Pool
}

func NewPostgresPool(ctx context.Context, connString string, maxConns int) (*PostgresDB, error) {
	config, err := pgxpool.ParseConfig(connString)
	if err != nil {
		return nil, fmt.Errorf("failed to parse connection string: %w", err)
	}

	config.MaxConns = int32(maxConns)
	config.MinConns = int32(maxConns / 4)
	config.MaxConnLifetime = 30 * time.Minute
	config.MaxConnIdleTime = 5 * time.Minute
	config.HealthCheckPeriod = 1 * time.Minute

	pool, err := pgxpool.NewWithConfig(ctx, config)
	if err != nil {
		return nil, fmt.Errorf("failed to create connection pool: %w", err)
	}

	// Test connection
	if err := pool.Ping(ctx); err != nil {
		return nil, fmt.Errorf("failed to ping database: %w", err)
	}

	log.WithField("max_connections", maxConns).Info("Database connection pool established")
	return &PostgresDB{pool: pool}, nil
}

func (db *PostgresDB) Close() {
	db.pool.Close()
}

func (db *PostgresDB) Ping(ctx context.Context) error {
	return db.pool.Ping(ctx)
}

func (db *PostgresDB) Pool() *pgxpool.Pool {
	return db.pool
}

// RunMigrations creates the necessary database tables
func RunMigrations(ctx context.Context, db *PostgresDB) error {
	migrations := []string{
		`CREATE TABLE IF NOT EXISTS devices (
			id VARCHAR(64) PRIMARY KEY,
			name VARCHAR(255) NOT NULL,
			type VARCHAR(64) NOT NULL,
			status VARCHAR(32) DEFAULT 'offline',
			firmware_version VARCHAR(32),
			last_seen TIMESTAMPTZ,
			created_at TIMESTAMPTZ DEFAULT NOW(),
			updated_at TIMESTAMPTZ DEFAULT NOW(),
			metadata JSONB DEFAULT '{}'::jsonb
		)`,

		`CREATE TABLE IF NOT EXISTS telemetry (
			id BIGSERIAL PRIMARY KEY,
			device_id VARCHAR(64) NOT NULL REFERENCES devices(id) ON DELETE CASCADE,
			timestamp TIMESTAMPTZ NOT NULL,
			cpu_usage DOUBLE PRECISION,
			cpu_temperature DOUBLE PRECISION,
			cpu_cores INTEGER,
			per_core_usage JSONB,
			memory_total BIGINT,
			memory_used BIGINT,
			memory_available BIGINT,
			memory_usage DOUBLE PRECISION,
			disk_total BIGINT,
			disk_used BIGINT,
			disk_available BIGINT,
			disk_usage DOUBLE PRECISION,
			disk_read BIGINT,
			disk_write BIGINT,
			network_sent BIGINT,
			network_received BIGINT,
			packets_sent BIGINT,
			packets_received BIGINT,
			uptime DOUBLE PRECISION,
			process_count INTEGER,
			load_1min DOUBLE PRECISION,
			load_5min DOUBLE PRECISION,
			load_15min DOUBLE PRECISION,
			created_at TIMESTAMPTZ DEFAULT NOW()
		)`,

		`CREATE INDEX IF NOT EXISTS idx_telemetry_device_timestamp 
		 ON telemetry (device_id, timestamp DESC)`,

		`CREATE INDEX IF NOT EXISTS idx_telemetry_timestamp 
		 ON telemetry (timestamp DESC)`,

		`CREATE INDEX IF NOT EXISTS idx_devices_status 
		 ON devices (status)`,

		// Hypertable for time-series optimization (if using TimescaleDB)
		// `SELECT create_hypertable('telemetry', 'timestamp', if_not_exists => TRUE)`,

		`CREATE TABLE IF NOT EXISTS telemetry_aggregates (
			id BIGSERIAL PRIMARY KEY,
			device_id VARCHAR(64) NOT NULL,
			interval_type VARCHAR(8) NOT NULL,
			start_time TIMESTAMPTZ NOT NULL,
			end_time TIMESTAMPTZ NOT NULL,
			data_points INTEGER,
			cpu_avg DOUBLE PRECISION,
			cpu_max DOUBLE PRECISION,
			cpu_min DOUBLE PRECISION,
			memory_avg DOUBLE PRECISION,
			memory_max DOUBLE PRECISION,
			disk_avg DOUBLE PRECISION,
			load_avg DOUBLE PRECISION,
			created_at TIMESTAMPTZ DEFAULT NOW(),
			UNIQUE(device_id, interval_type, start_time)
		)`,

		`CREATE INDEX IF NOT EXISTS idx_aggregates_device_interval 
		 ON telemetry_aggregates (device_id, interval_type, start_time DESC)`,
	}

	for _, migration := range migrations {
		if _, err := db.pool.Exec(ctx, migration); err != nil {
			return fmt.Errorf("migration failed: %w", err)
		}
	}

	log.Info("Database migrations completed successfully")
	return nil
}

// InsertTelemetry inserts a single telemetry record
func (db *PostgresDB) InsertTelemetry(ctx context.Context, data *models.TelemetryData) error {
	perCoreJSON, _ := json.Marshal(data.CPU.PerCoreUsage)

	_, err := db.pool.Exec(ctx, `
		INSERT INTO telemetry (
			device_id, timestamp, cpu_usage, cpu_temperature, cpu_cores, per_core_usage,
			memory_total, memory_used, memory_available, memory_usage,
			disk_total, disk_used, disk_available, disk_usage, disk_read, disk_write,
			network_sent, network_received, packets_sent, packets_received,
			uptime, process_count, load_1min, load_5min, load_15min
		) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23, $24, $25)
	`,
		data.DeviceID, data.Timestamp,
		data.CPU.UsagePercent, data.CPU.Temperature, data.CPU.Cores, perCoreJSON,
		data.Memory.TotalBytes, data.Memory.UsedBytes, data.Memory.AvailableBytes, data.Memory.UsagePercent,
		data.Disk.TotalBytes, data.Disk.UsedBytes, data.Disk.AvailableBytes, data.Disk.UsagePercent, data.Disk.ReadBytes, data.Disk.WriteBytes,
		data.Network.BytesSent, data.Network.BytesReceived, data.Network.PacketsSent, data.Network.PacketsReceived,
		data.System.UptimeSeconds, data.System.ProcessCount, data.System.LoadAverage1Min, data.System.LoadAverage5Min, data.System.LoadAverage15Min,
	)
	return err
}

// InsertTelemetryBatch inserts multiple telemetry records efficiently
func (db *PostgresDB) InsertTelemetryBatch(ctx context.Context, batch []models.TelemetryData) error {
	if len(batch) == 0 {
		return nil
	}

	tx, err := db.pool.Begin(ctx)
	if err != nil {
		return fmt.Errorf("failed to begin transaction: %w", err)
	}
	defer tx.Rollback(ctx)

	_, err = tx.CopyFrom(
		ctx,
		pgx.Identifier{"telemetry"},
		[]string{
			"device_id", "timestamp", "cpu_usage", "cpu_temperature", "cpu_cores", "per_core_usage",
			"memory_total", "memory_used", "memory_available", "memory_usage",
			"disk_total", "disk_used", "disk_available", "disk_usage", "disk_read", "disk_write",
			"network_sent", "network_received", "packets_sent", "packets_received",
			"uptime", "process_count", "load_1min", "load_5min", "load_15min",
		},
		pgx.CopyFromSlice(len(batch), func(i int) ([]interface{}, error) {
			data := batch[i]
			perCoreJSON, _ := json.Marshal(data.CPU.PerCoreUsage)
			return []interface{}{
				data.DeviceID, data.Timestamp,
				data.CPU.UsagePercent, data.CPU.Temperature, data.CPU.Cores, perCoreJSON,
				data.Memory.TotalBytes, data.Memory.UsedBytes, data.Memory.AvailableBytes, data.Memory.UsagePercent,
				data.Disk.TotalBytes, data.Disk.UsedBytes, data.Disk.AvailableBytes, data.Disk.UsagePercent, data.Disk.ReadBytes, data.Disk.WriteBytes,
				data.Network.BytesSent, data.Network.BytesReceived, data.Network.PacketsSent, data.Network.PacketsReceived,
				data.System.UptimeSeconds, data.System.ProcessCount, data.System.LoadAverage1Min, data.System.LoadAverage5Min, data.System.LoadAverage15Min,
			}, nil
		}),
	)

	if err != nil {
		return fmt.Errorf("failed to copy data: %w", err)
	}

	return tx.Commit(ctx)
}

// GetLatestTelemetry retrieves the most recent telemetry for a device
func (db *PostgresDB) GetLatestTelemetry(ctx context.Context, deviceID string) (*models.TelemetryData, error) {
	var data models.TelemetryData
	var perCoreJSON []byte

	err := db.pool.QueryRow(ctx, `
		SELECT device_id, timestamp, cpu_usage, cpu_temperature, cpu_cores, per_core_usage,
			   memory_total, memory_used, memory_available, memory_usage,
			   disk_total, disk_used, disk_available, disk_usage, disk_read, disk_write,
			   network_sent, network_received, packets_sent, packets_received,
			   uptime, process_count, load_1min, load_5min, load_15min
		FROM telemetry
		WHERE device_id = $1
		ORDER BY timestamp DESC
		LIMIT 1
	`, deviceID).Scan(
		&data.DeviceID, &data.Timestamp,
		&data.CPU.UsagePercent, &data.CPU.Temperature, &data.CPU.Cores, &perCoreJSON,
		&data.Memory.TotalBytes, &data.Memory.UsedBytes, &data.Memory.AvailableBytes, &data.Memory.UsagePercent,
		&data.Disk.TotalBytes, &data.Disk.UsedBytes, &data.Disk.AvailableBytes, &data.Disk.UsagePercent, &data.Disk.ReadBytes, &data.Disk.WriteBytes,
		&data.Network.BytesSent, &data.Network.BytesReceived, &data.Network.PacketsSent, &data.Network.PacketsReceived,
		&data.System.UptimeSeconds, &data.System.ProcessCount, &data.System.LoadAverage1Min, &data.System.LoadAverage5Min, &data.System.LoadAverage15Min,
	)

	if err != nil {
		return nil, err
	}

	json.Unmarshal(perCoreJSON, &data.CPU.PerCoreUsage)
	return &data, nil
}

// GetTelemetryRange retrieves telemetry data within a time range
func (db *PostgresDB) GetTelemetryRange(ctx context.Context, deviceID string, start, end time.Time, limit int) ([]models.TelemetryData, error) {
	rows, err := db.pool.Query(ctx, `
		SELECT device_id, timestamp, cpu_usage, cpu_temperature, cpu_cores, per_core_usage,
			   memory_total, memory_used, memory_available, memory_usage,
			   disk_total, disk_used, disk_available, disk_usage, disk_read, disk_write,
			   network_sent, network_received, packets_sent, packets_received,
			   uptime, process_count, load_1min, load_5min, load_15min
		FROM telemetry
		WHERE device_id = $1 AND timestamp BETWEEN $2 AND $3
		ORDER BY timestamp DESC
		LIMIT $4
	`, deviceID, start, end, limit)

	if err != nil {
		return nil, err
	}
	defer rows.Close()

	var results []models.TelemetryData
	for rows.Next() {
		var data models.TelemetryData
		var perCoreJSON []byte

		if err := rows.Scan(
			&data.DeviceID, &data.Timestamp,
			&data.CPU.UsagePercent, &data.CPU.Temperature, &data.CPU.Cores, &perCoreJSON,
			&data.Memory.TotalBytes, &data.Memory.UsedBytes, &data.Memory.AvailableBytes, &data.Memory.UsagePercent,
			&data.Disk.TotalBytes, &data.Disk.UsedBytes, &data.Disk.AvailableBytes, &data.Disk.UsagePercent, &data.Disk.ReadBytes, &data.Disk.WriteBytes,
			&data.Network.BytesSent, &data.Network.BytesReceived, &data.Network.PacketsSent, &data.Network.PacketsReceived,
			&data.System.UptimeSeconds, &data.System.ProcessCount, &data.System.LoadAverage1Min, &data.System.LoadAverage5Min, &data.System.LoadAverage15Min,
		); err != nil {
			return nil, err
		}

		json.Unmarshal(perCoreJSON, &data.CPU.PerCoreUsage)
		results = append(results, data)
	}

	return results, rows.Err()
}

// UpsertDevice creates or updates a device
func (db *PostgresDB) UpsertDevice(ctx context.Context, device *models.Device) error {
	metadataJSON, _ := json.Marshal(device.Metadata)

	_, err := db.pool.Exec(ctx, `
		INSERT INTO devices (id, name, type, status, firmware_version, last_seen, metadata)
		VALUES ($1, $2, $3, $4, $5, $6, $7)
		ON CONFLICT (id) DO UPDATE SET
			name = EXCLUDED.name,
			type = EXCLUDED.type,
			status = EXCLUDED.status,
			firmware_version = EXCLUDED.firmware_version,
			last_seen = EXCLUDED.last_seen,
			metadata = EXCLUDED.metadata,
			updated_at = NOW()
	`, device.ID, device.Name, device.Type, device.Status, device.FirmwareVer, device.LastSeen, metadataJSON)

	return err
}

// GetDevice retrieves a device by ID
func (db *PostgresDB) GetDevice(ctx context.Context, deviceID string) (*models.Device, error) {
	var device models.Device
	var metadataJSON []byte

	err := db.pool.QueryRow(ctx, `
		SELECT id, name, type, status, firmware_version, last_seen, created_at, updated_at, metadata
		FROM devices WHERE id = $1
	`, deviceID).Scan(
		&device.ID, &device.Name, &device.Type, &device.Status,
		&device.FirmwareVer, &device.LastSeen, &device.CreatedAt, &device.UpdatedAt, &metadataJSON,
	)

	if err != nil {
		return nil, err
	}

	json.Unmarshal(metadataJSON, &device.Metadata)
	return &device, nil
}

// ListDevices retrieves all devices with optional filtering
func (db *PostgresDB) ListDevices(ctx context.Context, status string, limit, offset int) ([]models.Device, int64, error) {
	var total int64
	var args []interface{}
	query := "SELECT id, name, type, status, firmware_version, last_seen, created_at, updated_at FROM devices"
	countQuery := "SELECT COUNT(*) FROM devices"

	if status != "" {
		query += " WHERE status = $1"
		countQuery += " WHERE status = $1"
		args = append(args, status)
	}

	if err := db.pool.QueryRow(ctx, countQuery, args...).Scan(&total); err != nil {
		return nil, 0, err
	}

	query += " ORDER BY last_seen DESC LIMIT $" + fmt.Sprint(len(args)+1) + " OFFSET $" + fmt.Sprint(len(args)+2)
	args = append(args, limit, offset)

	rows, err := db.pool.Query(ctx, query, args...)
	if err != nil {
		return nil, 0, err
	}
	defer rows.Close()

	var devices []models.Device
	for rows.Next() {
		var device models.Device
		if err := rows.Scan(
			&device.ID, &device.Name, &device.Type, &device.Status,
			&device.FirmwareVer, &device.LastSeen, &device.CreatedAt, &device.UpdatedAt,
		); err != nil {
			return nil, 0, err
		}
		devices = append(devices, device)
	}

	return devices, total, rows.Err()
}

// UpdateDeviceStatus updates the status and last_seen time of a device
func (db *PostgresDB) UpdateDeviceStatus(ctx context.Context, deviceID, status string) error {
	_, err := db.pool.Exec(ctx, `
		UPDATE devices SET status = $1, last_seen = NOW(), updated_at = NOW()
		WHERE id = $2
	`, status, deviceID)
	return err
}
