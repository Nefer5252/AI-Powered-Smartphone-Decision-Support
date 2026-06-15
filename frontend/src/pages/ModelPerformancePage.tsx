import { useCallback, useEffect, useRef, useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { getApiErrorMessage, getArtifacts, getPublicApiUrl } from '../api/client';
import type { ArtifactsResponse } from '../api/client';

const MODEL_LABELS: Record<string, string> = {
  model_1: 'YOLO11n (1024px)',
  model_2: 'YOLO11s (640px)',
  model_3: 'YOLO11s (640px, cos_lr)',
};

const MODEL_DESCRIPTIONS: Record<string, string> = {
  model_1: 'Nano variant - optimized for faster local inference',
  model_2: 'Small variant - balances model capacity and local inference speed',
  model_3: 'Small variant with cosine LR scheduler',
};

const GALLERY_LABELS: Record<string, string> = {
  confusion_matrix_normalized: 'Normalized Confusion Matrix',
  BoxPR_curve: 'Precision-Recall Curve',
  BoxF1_curve: 'F1 Confidence Curve',
  BoxP_curve: 'Precision Curve',
  BoxR_curve: 'Recall Curve',
  results: 'Training Results',
};

const METRIC_LABELS: Record<string, string> = {
  'metrics/precision(B)': 'Precision',
  'metrics/recall(B)': 'Recall',
  'metrics/mAP50(B)': 'mAP@50',
  'metrics/mAP50-95(B)': 'mAP@50-95',
};

function displayMetrics(metrics: Record<string, number | string> | null) {
  if (!metrics) return null;
  const out: Record<string, string> = {};
  for (const [key, label] of Object.entries(METRIC_LABELS)) {
    const val = metrics[key];
    if (val !== undefined) {
      const num = typeof val === 'string' ? parseFloat(val) : val;
      out[label] = (num * 100).toFixed(1) + '%';
    }
  }
  return out;
}

export default function ModelPerformancePage() {
  const [data, setData] = useState<ArtifactsResponse | null>(null);
  const [activeModel, setActiveModel] = useState('model_3');
  const [selectedImage, setSelectedImage] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const closeButtonRef = useRef<HTMLButtonElement>(null);
  const restoreFocusRef = useRef<HTMLElement | null>(null);

  const loadArtifacts = useCallback((isRetry = false) => {
    if (isRetry) {
      setLoading(true);
      setError('');
    }
    getArtifacts()
      .then(setData)
      .catch((requestError) => setError(getApiErrorMessage(
        requestError,
        'Could not load model evidence.',
      )))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    void getArtifacts()
      .then(setData)
      .catch((requestError) => setError(getApiErrorMessage(
        requestError,
        'Could not load model evidence.',
      )))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedImage) return;
    closeButtonRef.current?.focus();
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setSelectedImage(null);
      }
      if (event.key === 'Tab') {
        event.preventDefault();
        closeButtonRef.current?.focus();
      }
    };
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      restoreFocusRef.current?.focus();
    };
  }, [selectedImage]);

  const modelNames = data ? Object.keys(data).sort() : [];
  const active = data?.[activeModel] ?? null;
  const bestMetrics = active ? displayMetrics(active.best_metrics) : null;
  const lastMetrics = active ? displayMetrics(active.last_metrics) : null;

  const modelList = modelNames.length
    ? modelNames
    : ['model_1', 'model_2', 'model_3'];

  return (
    <motion.div
      className="model-perf-container"
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5 }}
    >
      <div className="page-header">
        <h1>Model <span className="gradient-text">Performance</span></h1>
        <p>Training metrics and visualizations for all YOLO models.</p>
      </div>

      <div className="model-picker card">
        <span className="model-picker-label">Select Model</span>
        <div className="model-picker-options">
          {modelList.map((name) => (
            <button
              key={name}
              className={`model-picker-btn${activeModel === name ? ' active' : ''}`}
              onClick={() => { setActiveModel(name); setSelectedImage(null); }}
            >
              <span className="model-picker-btn-label">{MODEL_LABELS[name] || name}</span>
              <span className="model-picker-btn-desc">{MODEL_DESCRIPTIONS[name] || ''}</span>
            </button>
          ))}
        </div>
      </div>

      {loading && <div className="card-static" role="status">Loading model evidence...</div>}
      {error && (
        <div className="error-message" role="alert">
          {error}
          <button className="btn btn-secondary mt-md" onClick={() => loadArtifacts(true)}>Retry</button>
        </div>
      )}

      {active && (
        <div className="card-static model-evidence-summary">
          <p>{active.evidence_label}</p>
          <p>
            ONNX size: <strong>{active.model_size_mb ?? 'Unavailable'} MB</strong>.
            {' '}Local CPU latency: <strong>{active.latency_ms ?? 'Unavailable'} ms</strong>.
          </p>
        </div>
      )}

      {bestMetrics && (
        <>
          <h3 className="section-subtitle">Best Epoch ({active?.best_epoch})</h3>
        <div className="metrics-grid">
          {Object.entries(bestMetrics).map(([label, value], i) => (
            <motion.div
              key={label}
              className="metric-card"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.06, duration: 0.3 }}
            >
              <div className="metric-value gradient-text">{value}</div>
              <div className="metric-label">{label}</div>
            </motion.div>
          ))}
        </div>
        </>
      )}

      {lastMetrics && (
        <>
          <h3 className="section-subtitle">Last Epoch ({active?.last_epoch})</h3>
          <div className="metrics-grid">
            {Object.entries(lastMetrics).map(([label, value]) => (
              <div key={label} className="metric-card">
                <div className="metric-value gradient-text">{value}</div>
                <div className="metric-label">{label}</div>
              </div>
            ))}
          </div>
        </>
      )}

      {active && active.images.length > 0 && (
        <>
          <h3 className="section-subtitle">Visualizations</h3>
          <div className="gallery-grid">
            {active.images.map((img) => {
              const baseKey =
                img.replace('.png', '').replace('.jpg', '').replace('.jpeg', '');
              const label =
                GALLERY_LABELS[baseKey] ||
                baseKey.replace(/_/g, ' ');
              const imgUrl = getPublicApiUrl(`/artifacts/${img}`);

              return (
                <motion.button
                  type="button"
                  key={img}
                  className="gallery-card"
                  layout
                  initial={{ opacity: 0, y: 16 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.35 }}
                  onClick={(event) => {
                    restoreFocusRef.current = event.currentTarget;
                    setSelectedImage(imgUrl);
                  }}
                >
                  <img
                    src={imgUrl}
                    alt={label}
                    className="gallery-thumb"
                    loading="lazy"
                  />
                  <div className="gallery-label">{label}</div>
                </motion.button>
              );
            })}
          </div>
        </>
      )}

      {!loading && !active && (
        <motion.div
          className="card-static"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          style={{ padding: '48px 32px', textAlign: 'center' }}
        >
          <p style={{ color: 'var(--ink-muted)' }}>No training artifacts found for this model.</p>
        </motion.div>
      )}

      <AnimatePresence>
        {selectedImage && (
          <motion.div
            className="lightbox-overlay"
            role="dialog"
            aria-modal="true"
            aria-label="Model evidence image"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={() => setSelectedImage(null)}
          >
            <motion.div
              className="lightbox-content"
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              transition={{ duration: 0.2 }}
              onClick={(e) => e.stopPropagation()}
            >
              <img src={selectedImage} alt="Full size" className="lightbox-img" />
              <button
                ref={closeButtonRef}
                className="lightbox-close"
                onClick={() => setSelectedImage(null)}
              >
                Close ✕
              </button>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>
    </motion.div>
  );
}
