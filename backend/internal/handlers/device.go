package handlers

import (
	"encoding/json"
	"net/http"
	"strconv"

	"sysmonitor-backend/internal/database"
	"sysmonitor-backend/internal/models"

	"github.com/gorilla/mux"
)

type DeviceHandler struct {
	db *database.PostgresDB
}

func NewDeviceHandler(db *database.PostgresDB) *DeviceHandler {
	return &DeviceHandler{db: db}
}

// ListDevices returns all registered devices
func (h *DeviceHandler) ListDevices(w http.ResponseWriter, r *http.Request) {
	status := r.URL.Query().Get("status")
	page := parseIntQueryParam(r, "page", 1)
	perPage := parseIntQueryParam(r, "per_page", 20)

	if perPage > 100 {
		perPage = 100
	}

	offset := (page - 1) * perPage

	devices, total, err := h.db.ListDevices(r.Context(), status, perPage, offset)
	if err != nil {
		writeDeviceError(w, http.StatusInternalServerError, "Failed to list devices")
		return
	}

	totalPages := int(total) / perPage
	if int(total)%perPage > 0 {
		totalPages++
	}

	writeDeviceJSON(w, http.StatusOK, models.APIResponse{
		Success: true,
		Data:    devices,
		Meta: &models.MetaInfo{
			Page:       page,
			PerPage:    perPage,
			Total:      total,
			TotalPages: totalPages,
		},
	})
}

// GetDevice returns a specific device by ID
func (h *DeviceHandler) GetDevice(w http.ResponseWriter, r *http.Request) {
	vars := mux.Vars(r)
	deviceID := vars["device_id"]

	device, err := h.db.GetDevice(r.Context(), deviceID)
	if err != nil {
		writeDeviceError(w, http.StatusNotFound, "Device not found")
		return
	}

	writeDeviceJSON(w, http.StatusOK, models.APIResponse{
		Success: true,
		Data:    device,
	})
}

// UpdateDeviceStatus updates the status of a device
func (h *DeviceHandler) UpdateDeviceStatus(w http.ResponseWriter, r *http.Request) {
	vars := mux.Vars(r)
	deviceID := vars["device_id"]

	var req struct {
		Status string `json:"status"`
	}

	if err := json.NewDecoder(r.Body).Decode(&req); err != nil {
		writeDeviceError(w, http.StatusBadRequest, "Invalid request body")
		return
	}

	if req.Status != "online" && req.Status != "offline" && req.Status != "maintenance" {
		writeDeviceError(w, http.StatusBadRequest, "Invalid status value")
		return
	}

	if err := h.db.UpdateDeviceStatus(r.Context(), deviceID, req.Status); err != nil {
		writeDeviceError(w, http.StatusInternalServerError, "Failed to update device status")
		return
	}

	writeDeviceJSON(w, http.StatusOK, models.APIResponse{
		Success: true,
		Data: map[string]string{
			"device_id": deviceID,
			"status":    req.Status,
		},
	})
}

func writeDeviceJSON(w http.ResponseWriter, status int, data interface{}) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	json.NewEncoder(w).Encode(data)
}

func writeDeviceError(w http.ResponseWriter, status int, message string) {
	writeDeviceJSON(w, status, models.APIResponse{
		Success: false,
		Error:   message,
	})
}

func parseIntQueryParam(r *http.Request, param string, defaultVal int) int {
	if val := r.URL.Query().Get(param); val != "" {
		if i, err := strconv.Atoi(val); err == nil && i > 0 {
			return i
		}
	}
	return defaultVal
}
