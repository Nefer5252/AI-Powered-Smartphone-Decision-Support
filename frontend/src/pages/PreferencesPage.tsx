import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from 'recharts';
import {
  runPairwiseRanking,
  runRanking,
  submitPreferences,
  validatePairwisePreferences,
  getApiErrorMessage,
} from '../api/client';
import type {
  PairwisePreferencesResponse,
  PreferencesRequest,
  RankingResponse,
} from '../types';

type PreferenceKey = keyof PreferencesRequest;

const CRITERIA = [
  { key: 'price', id: 'price', label: 'Price Sensitivity', desc: 'How important is a lower price?' },
  { key: 'battery', id: 'battery', label: 'Battery Life', desc: 'Long-lasting battery matters?' },
  { key: 'camera', id: 'camera_score', label: 'Camera Quality', desc: 'Photo and video performance' },
  { key: 'antutu', id: 'antutu', label: 'Performance', desc: 'Raw processing power (AnTuTu)' },
  { key: 'storage', id: 'storage', label: 'Storage Capacity', desc: 'How much storage do you need?' },
  { key: 'weight', id: 'weight', label: 'Lightweight', desc: 'Prefer a lighter phone?' },
  { key: 'charging', id: 'charging', label: 'Charging Speed', desc: 'Fast charging capability' },
  { key: 'screen_ratio', id: 'screen_ratio', label: 'Screen Size', desc: 'Edge-to-edge display ratio' },
] satisfies Array<{ key: PreferenceKey; id: string; label: string; desc: string }>;

const PAIRS = CRITERIA.flatMap((left, leftIndex) =>
  CRITERIA.slice(leftIndex + 1).map((right, offset) => ({
    left,
    right,
    leftIndex,
    rightIndex: leftIndex + offset + 1,
    key: `${left.id}:${right.id}`,
  })),
);

function saatyValue(position: number): number {
  if (position === 8) return 1;
  return position < 8 ? 1 / (9 - position) : position - 7;
}

function comparisonLabel(position: number, left: string, right: string): string {
  if (position === 8) return 'Equally important';
  const strength = Math.abs(position - 8) + 1;
  const preferred = position > 8 ? left : right;
  const words = strength >= 8 ? 'extremely' : strength >= 6 ? 'very strongly' : strength >= 4 ? 'strongly' : 'moderately';
  return `${preferred} is ${words} more important`;
}

const PRESETS: Record<string, Record<string, number>> = {
  balanced: { price: 50, battery: 50, camera: 50, antutu: 50, storage: 50, weight: 50, charging: 50, screen_ratio: 50 },
  camera_lover: { price: 30, battery: 40, camera: 100, antutu: 40, storage: 60, weight: 30, charging: 30, screen_ratio: 60 },
  budget: { price: 100, battery: 60, camera: 30, antutu: 30, storage: 40, weight: 40, charging: 30, screen_ratio: 20 },
  performance: { price: 20, battery: 50, camera: 50, antutu: 100, storage: 80, weight: 20, charging: 60, screen_ratio: 40 },
  battery_champion: { price: 40, battery: 100, camera: 40, antutu: 30, storage: 40, weight: 30, charging: 80, screen_ratio: 30 },
};

const PRESET_LABELS: Record<string, string> = {
  balanced: 'Balanced',
  camera_lover: 'Camera Lover',
  budget: 'Budget Conscious',
  performance: 'Performance First',
  battery_champion: 'Battery Champion',
};

const PIE_COLORS = ['#06b6d4', '#22d3ee', '#0891b2', '#0e7490', '#10b981', '#34d399', '#f59e0b', '#ef4444'];

interface Props {
  onRankingComplete: (data: RankingResponse) => void;
}

export default function PreferencesPage({ onRankingComplete }: Props) {
  const navigate = useNavigate();
  const [values, setValues] = useState<Record<string, number>>(PRESETS.balanced);
  const [activePreset, setActivePreset] = useState('balanced');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [mode, setMode] = useState<'direct' | 'pairwise'>('direct');
  const [comparisons, setComparisons] = useState<Record<string, number>>(
    Object.fromEntries(PAIRS.map((pair) => [pair.key, 8])),
  );
  const [pairwiseEvidence, setPairwiseEvidence] = useState<PairwisePreferencesResponse | null>(null);
  const [checkingConsistency, setCheckingConsistency] = useState(false);

  const setSlider = (key: string, val: number) => {
    setValues((prev) => ({ ...prev, [key]: val }));
    setActivePreset('');
  };

  const applyPreset = (name: string) => {
    setValues(PRESETS[name]);
    setActivePreset(name);
  };

  const pieData = CRITERIA.map((c) => ({
    name: c.label,
    value: values[c.key] || 1,
  }));

  const pairwiseMatrix = useMemo(() => {
    const matrix = CRITERIA.map(() => CRITERIA.map(() => 1));
    PAIRS.forEach((pair) => {
      const value = saatyValue(comparisons[pair.key]);
      matrix[pair.leftIndex][pair.rightIndex] = value;
      matrix[pair.rightIndex][pair.leftIndex] = 1 / value;
    });
    return matrix;
  }, [comparisons]);

  useEffect(() => {
    if (mode !== 'pairwise') return;
    const timer = window.setTimeout(() => {
      validatePairwisePreferences(pairwiseMatrix)
        .then(setPairwiseEvidence)
        .catch(() => setPairwiseEvidence(null))
        .finally(() => setCheckingConsistency(false));
    }, 250);
    return () => window.clearTimeout(timer);
  }, [mode, pairwiseMatrix]);

  const handleRun = async () => {
    setLoading(true);
    setError('');
    try {
      let ranking: RankingResponse;
      if (mode === 'pairwise') {
        ranking = await runPairwiseRanking(pairwiseMatrix);
      } else {
        const normalized = {} as PreferencesRequest;
        CRITERIA.forEach((c) => { normalized[c.key] = (values[c.key] || 50) / 100; });
        const { weights } = await submitPreferences(normalized);
        ranking = await runRanking(weights);
      }
      onRankingComplete(ranking);
      localStorage.setItem('latestRankingId', ranking.ranking_id);
      navigate(`/analyses/${ranking.ranking_id}/results`);
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'Analysis failed. Please try again.'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
      <div className="page-header">
        <h1>Set Your <span className="gradient-text">Priorities</span></h1>
        <p>Adjust the sliders to tell us what matters most to you in a smartphone.</p>
      </div>

      <div className="preference-mode-selector card-static">
        <button
          className={`preset-btn${mode === 'direct' ? ' active' : ''}`}
          onClick={() => setMode('direct')}
        >
          Simple Sliders
        </button>
        <button
          className={`preset-btn${mode === 'pairwise' ? ' active' : ''}`}
          onClick={() => {
            setCheckingConsistency(true);
            setMode('pairwise');
          }}
        >
          Pairwise AHP
        </button>
      </div>

      {mode === 'direct' ? (
        <div className="preferences-layout">
        {/* Sliders panel */}
        <div className="sliders-panel">
          {CRITERIA.map((c) => (
            <div key={c.key} className="card slider-card">
              <div className="slider-header">
                <label className="slider-label" htmlFor={`slider-${c.key}`}>{c.label}</label>
                <output
                  className="slider-value"
                  id={`value-${c.key}`}
                  htmlFor={`slider-${c.key}`}
                >
                  {values[c.key]}
                </output>
              </div>
              <p id={`description-${c.key}`} className="text-sm text-secondary">{c.desc}</p>
              <input
                type="range"
                min={0}
                max={100}
                value={values[c.key]}
                onChange={(e) => setSlider(c.key, +e.target.value)}
                id={`slider-${c.key}`}
                aria-describedby={`description-${c.key} value-${c.key}`}
              />
              <div className="slider-labels-row">
                <span>Not Important</span>
                <span>Very Important</span>
              </div>
            </div>
          ))}
        </div>

        {/* Presets & chart panel */}
        <div className="presets-panel">
          <div className="card-static presets-section">
            <h4>Quick Presets</h4>
            <div className="preset-buttons">
              {Object.entries(PRESET_LABELS).map(([key, label]) => (
                <button
                  key={key}
                  className={`preset-btn${activePreset === key ? ' active' : ''}`}
                  onClick={() => applyPreset(key)}
                  id={`preset-${key}`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="card-static weight-chart-container">
            <h4>Weight Distribution</h4>
            <ResponsiveContainer width="100%" height={220}>
              <PieChart>
                <Pie data={pieData} cx="50%" cy="50%" innerRadius={50} outerRadius={80} paddingAngle={3} dataKey="value">
                  {pieData.map((_, i) => (
                    <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{ background: '#1a1f2e', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, color: '#f8fafc' }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>

          <div className="card-static run-analysis-container" role="status" aria-live="polite">
            <button
              className="btn btn-primary btn-lg"
              onClick={handleRun}
              disabled={loading}
              id="btn-run-analysis"
            >
              {loading ? (
                <><span className="spinner spinner-inline" /> Analyzing...</>
              ) : (
                'Run Analysis'
              )}
            </button>
            {error && <div className="error-message mt-lg" role="alert">{error}</div>}
          </div>
        </div>
        </div>
      ) : (
        <div className="pairwise-layout">
          <div className="card-static pairwise-intro">
            <h3>Compare Each Priority</h3>
            <p>
              Move each control toward the criterion that matters more. The scale follows
              Saaty&apos;s 1-9 comparison scale.
            </p>
            <div
              className={`consistency-status ${
                pairwiseEvidence?.is_consistent ? 'consistent' : 'inconsistent'
              }`}
              aria-live="polite"
            >
              {checkingConsistency && 'Checking consistency...'}
              {!checkingConsistency && pairwiseEvidence && (
                <>
                  Consistency ratio: {(pairwiseEvidence.consistency_ratio * 100).toFixed(1)}%.
                  {' '}
                  {pairwiseEvidence.is_consistent
                    ? 'Your judgments are consistent.'
                    : 'Review conflicting comparisons. A ratio at or below 10% is recommended.'}
                </>
              )}
            </div>
          </div>
          <div className="pairwise-comparisons">
            {PAIRS.map((pair) => {
              const position = comparisons[pair.key];
              return (
                <div className="card pairwise-card" key={pair.key}>
                  <div className="pairwise-labels">
                    <strong>{pair.left.label}</strong>
                    <span>versus</span>
                    <strong>{pair.right.label}</strong>
                  </div>
                  <input
                    type="range"
                    min={0}
                    max={16}
                    value={position}
                    aria-label={`${pair.left.label} compared with ${pair.right.label}`}
                    onChange={(event) => {
                      const next = Number(event.target.value);
                      setCheckingConsistency(true);
                      setComparisons((current) => ({ ...current, [pair.key]: next }));
                    }}
                  />
                  <output>{comparisonLabel(position, pair.left.label, pair.right.label)}</output>
                </div>
              );
            })}
          </div>
          <div className="card-static run-analysis-container" role="status" aria-live="polite">
            <button
              className="btn btn-primary btn-lg"
              onClick={handleRun}
              disabled={loading || checkingConsistency}
            >
              {loading ? 'Analyzing...' : 'Run Pairwise Analysis'}
            </button>
            {error && <div className="error-message mt-lg" role="alert">{error}</div>}
          </div>
        </div>
      )}
    </motion.div>
  );
}
