package main

import (
	"context"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"sysmonitor-backend/internal/config"
	"sysmonitor-backend/internal/database"
	"sysmonitor-backend/internal/handlers"
	"sysmonitor-backend/internal/middleware"
	"sysmonitor-backend/internal/processor"

	"github.com/gorilla/mux"
	"github.com/joho/godotenv"
	"github.com/prometheus/client_golang/prometheus/promhttp"
	"github.com/rs/cors"
	log "github.com/sirupsen/logrus"
)

func main() {
	// Load environment variables
	if err := godotenv.Load(); err != nil {
		log.Warn("No .env file found, using environment variables")
	}

	// Initialize configuration
	cfg := config.Load()

	// Configure logging
	setupLogging(cfg.LogLevel)

	log.WithFields(log.Fields{
		"version": "1.0.0",
		"env":     cfg.Environment,
	}).Info("Starting SysMonitor Backend")

	// Initialize database connection pool
	ctx := context.Background()
	db, err := database.NewPostgresPool(ctx, cfg.DatabaseURL, cfg.DBMaxConnections)
	if err != nil {
		log.WithError(err).Fatal("Failed to connect to database")
	}
	defer db.Close()

	// Run database migrations
	if err := database.RunMigrations(ctx, db); err != nil {
		log.WithError(err).Fatal("Failed to run database migrations")
	}

	// Initialize telemetry processor with worker pool
	proc := processor.NewTelemetryProcessor(db, cfg.WorkerPoolSize)
	proc.Start(ctx)
	defer proc.Stop()

	// Initialize handlers
	telemetryHandler := handlers.NewTelemetryHandler(proc)
	deviceHandler := handlers.NewDeviceHandler(db)
	healthHandler := handlers.NewHealthHandler(db)

	// Setup router
	router := mux.NewRouter()

	// API v1 routes
	api := router.PathPrefix("/api/v1").Subrouter()
	api.Use(middleware.RequestID)
	api.Use(middleware.Logging)
	api.Use(middleware.RateLimit(cfg.RateLimitRPS))

	// Telemetry endpoints
	api.HandleFunc("/telemetry", telemetryHandler.IngestTelemetry).Methods("POST")
	api.HandleFunc("/telemetry/{device_id}", telemetryHandler.GetDeviceTelemetry).Methods("GET")
	api.HandleFunc("/telemetry/{device_id}/latest", telemetryHandler.GetLatestTelemetry).Methods("GET")
	api.HandleFunc("/telemetry/{device_id}/aggregate", telemetryHandler.GetAggregatedTelemetry).Methods("GET")

	// Device endpoints
	api.HandleFunc("/devices", deviceHandler.ListDevices).Methods("GET")
	api.HandleFunc("/devices/{device_id}", deviceHandler.GetDevice).Methods("GET")
	api.HandleFunc("/devices/{device_id}/status", deviceHandler.UpdateDeviceStatus).Methods("PUT")

	// Health and metrics endpoints
	router.HandleFunc("/health", healthHandler.Health).Methods("GET")
	router.HandleFunc("/ready", healthHandler.Ready).Methods("GET")
	router.Handle("/metrics", promhttp.Handler())

	// CORS configuration
	corsHandler := cors.New(cors.Options{
		AllowedOrigins:   cfg.AllowedOrigins,
		AllowedMethods:   []string{"GET", "POST", "PUT", "DELETE", "OPTIONS"},
		AllowedHeaders:   []string{"Content-Type", "Authorization", "X-Request-ID"},
		AllowCredentials: true,
	})

	// Create HTTP server
	server := &http.Server{
		Addr:         ":" + cfg.Port,
		Handler:      corsHandler.Handler(router),
		ReadTimeout:  15 * time.Second,
		WriteTimeout: 15 * time.Second,
		IdleTimeout:  60 * time.Second,
	}

	// Start server in goroutine
	go func() {
		log.WithField("port", cfg.Port).Info("HTTP server starting")
		if err := server.ListenAndServe(); err != nil && err != http.ErrServerClosed {
			log.WithError(err).Fatal("HTTP server failed")
		}
	}()

	// Graceful shutdown
	quit := make(chan os.Signal, 1)
	signal.Notify(quit, syscall.SIGINT, syscall.SIGTERM)
	<-quit

	log.Info("Shutting down server...")

	shutdownCtx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()

	if err := server.Shutdown(shutdownCtx); err != nil {
		log.WithError(err).Error("Server forced to shutdown")
	}

	log.Info("Server shutdown complete")
}

func setupLogging(level string) {
	log.SetFormatter(&log.JSONFormatter{
		TimestampFormat: time.RFC3339Nano,
	})

	switch level {
	case "debug":
		log.SetLevel(log.DebugLevel)
	case "info":
		log.SetLevel(log.InfoLevel)
	case "warn":
		log.SetLevel(log.WarnLevel)
	case "error":
		log.SetLevel(log.ErrorLevel)
	default:
		log.SetLevel(log.InfoLevel)
	}
}
