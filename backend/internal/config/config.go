package config

import (
	"os"
	"strconv"
	"strings"
)

type Config struct {
	// Server
	Port        string
	Environment string
	LogLevel    string

	// Database
	DatabaseURL      string
	DBMaxConnections int

	// Processing
	WorkerPoolSize int
	BatchSize      int

	// Rate Limiting
	RateLimitRPS int

	// CORS
	AllowedOrigins []string

	// AWS
	AWSRegion   string
	S3Bucket    string
	UseLocalS3  bool
}

func Load() *Config {
	return &Config{
		Port:             getEnv("PORT", "8080"),
		Environment:      getEnv("ENVIRONMENT", "development"),
		LogLevel:         getEnv("LOG_LEVEL", "info"),
		DatabaseURL:      getEnv("DATABASE_URL", "postgres://sysmonitor:sysmonitor@localhost:5432/sysmonitor?sslmode=disable"),
		DBMaxConnections: getEnvInt("DB_MAX_CONNECTIONS", 50),
		WorkerPoolSize:   getEnvInt("WORKER_POOL_SIZE", 10),
		BatchSize:        getEnvInt("BATCH_SIZE", 100),
		RateLimitRPS:     getEnvInt("RATE_LIMIT_RPS", 1000),
		AllowedOrigins:   getEnvSlice("ALLOWED_ORIGINS", []string{"*"}),
		AWSRegion:        getEnv("AWS_REGION", "us-east-1"),
		S3Bucket:         getEnv("S3_BUCKET", "sysmonitor-telemetry"),
		UseLocalS3:       getEnvBool("USE_LOCAL_S3", false),
	}
}

func getEnv(key, defaultValue string) string {
	if value := os.Getenv(key); value != "" {
		return value
	}
	return defaultValue
}

func getEnvInt(key string, defaultValue int) int {
	if value := os.Getenv(key); value != "" {
		if intValue, err := strconv.Atoi(value); err == nil {
			return intValue
		}
	}
	return defaultValue
}

func getEnvBool(key string, defaultValue bool) bool {
	if value := os.Getenv(key); value != "" {
		if boolValue, err := strconv.ParseBool(value); err == nil {
			return boolValue
		}
	}
	return defaultValue
}

func getEnvSlice(key string, defaultValue []string) []string {
	if value := os.Getenv(key); value != "" {
		return strings.Split(value, ",")
	}
	return defaultValue
}
