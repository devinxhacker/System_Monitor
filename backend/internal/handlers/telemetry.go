package handlers

import (
	"encoding/json"
	"net/http"
	"strconv"
	"time"

	"sysmonitor-backend/internal/models"
	"sysmonitor-backend/internal/processor"

	"github.com/gorilla/mux"
	log "github.com/sirupsen/logrus"
)

type TelemetryHandler struct {
	processor *processor.TelemetryProcessor
}

func NewTelemetryHandler(proc *processor.TelemetryProcessor) *TelemetryHandler {
	return &TelemetryHandler{processor: proc}
}

// IngestTelemetry handles incoming telemetry data from devices
func (h *TelemetryHandler) IngestTelemetry(w http.ResponseWriter, r *http.Request) {
	var batch []models.TelemetryData

	if err := json.NewDecoder(r.Body).Decode(&batch); err != nil {
		// Try single record
		var single models.TelemetryData
		r.Body.Close()
		
		// Re-read would require buffering, so we'll try to handle the error
		writeError(w, http.StatusBadRequest, "Invalid JSON payload")
		return
	}

	if len(batch) == 0 {
		writeError(w, http.StatusBadRequest, "Empty telemetry batch")
		return
	}

	// Set timestamp if not provided
	now := time.Now()
	for i := range batch {
		if batch[i].Timestamp.IsZero() {
			batch[i].Timestamp = now
		}
	}

	if err := h.processor.SubmitBatch(batch); err != nil {
		log.WithError(err).Error("Failed to submit telemetry batch")
		writeError(w, http.StatusServiceUnavailable, "Failed to queue telemetry data")
		return
	}

	writeJSON(w, http.StatusAccepted, models.APIResponse{
		Success: true,
		Data: map[string]interface{}{
			"accepted": len(batch),
		},
	})
}

// GetDeviceTelemetry retrieves telemetry history for a device
func (h *TelemetryHandler) GetDeviceTelemetry(w http.ResponseWriter, r *http.Request) {
	vars := mux.Vars(r)
	deviceID := vars["device_id"]

	// Parse query parameters
	start := parseTimeParam(r, "start", time.Now().Add(-1*time.Hour))
	end := parseTimeParam(r, "end", time.Now())
	limit := parseIntParam(r, "limit", 100)

	if limit > 1000 {
		limit = 1000
	}

	// This would need database access - placeholder response
	writeJSON(w, http.StatusOK, models.APIResponse{
		Success: true,
		Data: map[string]interface{}{
			"device_id": deviceID,
			"start":     start,
			"end":       end,
			"limit":     limit,
			"message":   "Use database query for actual data",
		},
	})
}

// GetLatestTelemetry retrieves the most recent telemetry for a device
func (h *TelemetryHandler) GetLatestTelemetry(w http.ResponseWriter, r *http.Request) {
	vars := mux.Vars(r)
	deviceID := vars["device_id"]

	writeJSON(w, http.StatusOK, models.APIResponse{
		Success: true,
		Data: map[string]interface{}{
			"device_id": deviceID,
			"message":   "Use database query for actual data",
		},
	})
}

// GetAggregatedTelemetry retrieves aggregated metrics for a device
func (h *TelemetryHandler) GetAggregatedTelemetry(w http.ResponseWriter, r *http.Request) {
	vars := mux.Vars(r)
	deviceID := vars["device_id"]
	interval := r.URL.Query().Get("interval")

	if interval == "" {
		interval = "1h"
	}

	writeJSON(w, http.StatusOK, models.APIResponse{
		Success: true,
		Data: map[string]interface{}{
			"device_id": deviceID,
			"interval":  interval,
			"message":   "Aggregation endpoint placeholder",
		},
	})
}

// Helper functions
func writeJSON(w http.ResponseWriter, status int, data interface{}) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	json.NewEncoder(w).Encode(data)
}

func writeError(w http.ResponseWriter, status int, message string) {
	writeJSON(w, status, models.APIResponse{
		Success: false,
		Error:   message,
	})
}

func parseTimeParam(r *http.Request, param string, defaultVal time.Time) time.Time {
	if val := r.URL.Query().Get(param); val != "" {
		if t, err := time.Parse(time.RFC3339, val); err == nil {
			return t
		}
	}
	return defaultVal
}

func parseIntParam(r *http.Request, param string, defaultVal int) int {
	if val := r.URL.Query().Get(param); val != "" {
		if i, err := strconv.Atoi(val); err == nil {
			return i
		}
	}
	return defaultVal
}
