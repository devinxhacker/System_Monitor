package processor

import (
	"context"
	"sync"
	"time"

	"sysmonitor-backend/internal/database"
	"sysmonitor-backend/internal/models"

	"github.com/prometheus/client_golang/prometheus"
	"github.com/prometheus/client_golang/prometheus/promauto"
	log "github.com/sirupsen/logrus"
	"golang.org/x/sync/errgroup"
)

var (
	telemetryProcessed = promauto.NewCounter(prometheus.CounterOpts{
		Name: "sysmonitor_telemetry_processed_total",
		Help: "Total number of telemetry records processed",
	})
	telemetryErrors = promauto.NewCounter(prometheus.CounterOpts{
		Name: "sysmonitor_telemetry_errors_total",
		Help: "Total number of telemetry processing errors",
	})
	telemetryQueueSize = promauto.NewGauge(prometheus.GaugeOpts{
		Name: "sysmonitor_telemetry_queue_size",
		Help: "Current size of the telemetry processing queue",
	})
	processingDuration = promauto.NewHistogram(prometheus.HistogramOpts{
		Name:    "sysmonitor_telemetry_processing_duration_seconds",
		Help:    "Duration of telemetry processing",
		Buckets: prometheus.DefBuckets,
	})
)

type TelemetryProcessor struct {
	db             *database.PostgresDB
	workerPoolSize int
	inputChan      chan models.TelemetryData
	batchChan      chan []models.TelemetryData
	wg             sync.WaitGroup
	ctx            context.Context
	cancel         context.CancelFunc

	// Batch configuration
	batchSize    int
	batchTimeout time.Duration

	// Device registration cache
	deviceCache sync.Map
}

func NewTelemetryProcessor(db *database.PostgresDB, workerPoolSize int) *TelemetryProcessor {
	return &TelemetryProcessor{
		db:             db,
		workerPoolSize: workerPoolSize,
		inputChan:      make(chan models.TelemetryData, 10000),
		batchChan:      make(chan []models.TelemetryData, 100),
		batchSize:      100,
		batchTimeout:   time.Second,
	}
}

func (p *TelemetryProcessor) Start(ctx context.Context) {
	p.ctx, p.cancel = context.WithCancel(ctx)

	// Start batch collector
	p.wg.Add(1)
	go p.batchCollector()

	// Start worker pool
	for i := 0; i < p.workerPoolSize; i++ {
		p.wg.Add(1)
		go p.worker(i)
	}

	// Start metrics reporter
	p.wg.Add(1)
	go p.metricsReporter()

	log.WithField("workers", p.workerPoolSize).Info("Telemetry processor started")
}

func (p *TelemetryProcessor) Stop() {
	p.cancel()
	close(p.inputChan)
	p.wg.Wait()
	log.Info("Telemetry processor stopped")
}

// Submit adds telemetry data to the processing queue
func (p *TelemetryProcessor) Submit(data models.TelemetryData) error {
	select {
	case p.inputChan <- data:
		return nil
	case <-p.ctx.Done():
		return p.ctx.Err()
	}
}

// SubmitBatch adds multiple telemetry records to the processing queue
func (p *TelemetryProcessor) SubmitBatch(data []models.TelemetryData) error {
	for _, d := range data {
		if err := p.Submit(d); err != nil {
			return err
		}
	}
	return nil
}

// batchCollector collects individual telemetry records into batches
func (p *TelemetryProcessor) batchCollector() {
	defer p.wg.Done()
	defer close(p.batchChan)

	batch := make([]models.TelemetryData, 0, p.batchSize)
	ticker := time.NewTicker(p.batchTimeout)
	defer ticker.Stop()

	for {
		select {
		case data, ok := <-p.inputChan:
			if !ok {
				// Channel closed, flush remaining batch
				if len(batch) > 0 {
					p.batchChan <- batch
				}
				return
			}

			batch = append(batch, data)
			if len(batch) >= p.batchSize {
				p.batchChan <- batch
				batch = make([]models.TelemetryData, 0, p.batchSize)
			}

		case <-ticker.C:
			if len(batch) > 0 {
				p.batchChan <- batch
				batch = make([]models.TelemetryData, 0, p.batchSize)
			}

		case <-p.ctx.Done():
			if len(batch) > 0 {
				p.batchChan <- batch
			}
			return
		}
	}
}

// worker processes batches of telemetry data
func (p *TelemetryProcessor) worker(id int) {
	defer p.wg.Done()

	log := log.WithField("worker_id", id)

	for batch := range p.batchChan {
		start := time.Now()

		if err := p.processBatch(batch); err != nil {
			log.WithError(err).Error("Failed to process batch")
			telemetryErrors.Add(float64(len(batch)))
		} else {
			telemetryProcessed.Add(float64(len(batch)))
		}

		processingDuration.Observe(time.Since(start).Seconds())
	}
}

// processBatch handles a batch of telemetry records
func (p *TelemetryProcessor) processBatch(batch []models.TelemetryData) error {
	if len(batch) == 0 {
		return nil
	}

	ctx, cancel := context.WithTimeout(p.ctx, 30*time.Second)
	defer cancel()

	// Ensure devices are registered
	g, gCtx := errgroup.WithContext(ctx)
	deviceIDs := make(map[string]bool)

	for _, data := range batch {
		if !deviceIDs[data.DeviceID] {
			deviceIDs[data.DeviceID] = true
			deviceID := data.DeviceID

			g.Go(func() error {
				return p.ensureDeviceRegistered(gCtx, deviceID)
			})
		}
	}

	if err := g.Wait(); err != nil {
		return err
	}

	// Insert telemetry batch
	return p.db.InsertTelemetryBatch(ctx, batch)
}

// ensureDeviceRegistered creates the device if it doesn't exist
func (p *TelemetryProcessor) ensureDeviceRegistered(ctx context.Context, deviceID string) error {
	// Check cache first
	if _, ok := p.deviceCache.Load(deviceID); ok {
		return p.db.UpdateDeviceStatus(ctx, deviceID, "online")
	}

	// Try to get device from database
	_, err := p.db.GetDevice(ctx, deviceID)
	if err == nil {
		p.deviceCache.Store(deviceID, true)
		return p.db.UpdateDeviceStatus(ctx, deviceID, "online")
	}

	// Create new device
	device := &models.Device{
		ID:          deviceID,
		Name:        deviceID,
		Type:        "linux-sensor",
		Status:      "online",
		FirmwareVer: "1.0.0",
		LastSeen:    time.Now(),
	}

	if err := p.db.UpsertDevice(ctx, device); err != nil {
		return err
	}

	p.deviceCache.Store(deviceID, true)
	return nil
}

// metricsReporter periodically reports queue metrics
func (p *TelemetryProcessor) metricsReporter() {
	defer p.wg.Done()

	ticker := time.NewTicker(5 * time.Second)
	defer ticker.Stop()

	for {
		select {
		case <-ticker.C:
			telemetryQueueSize.Set(float64(len(p.inputChan)))
		case <-p.ctx.Done():
			return
		}
	}
}
