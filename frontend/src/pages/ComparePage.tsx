import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts';
import { getSmartphones } from '../api/client';
import type { RankingEntry, RankingResponse, Smartphone } from '../types';

const CRITERIA_LABELS: Record<string, string> = {
  price: 'Price',
  battery: 'Battery',
  camera_score: 'Camera',
  antutu: 'Performance',
  storage: 'Storage',
  weight: 'Weight',
  charging: 'Charging',
  screen_ratio: 'Screen',
};

const CRITERIA_DIRECTIONS: Record<string, string> = {
  price: 'min',
  battery: 'max',
  camera_score: 'max',
  antutu: 'max',
  storage: 'max',
  weight: 'min',
  charging: 'max',
  screen_ratio: 'max',
};

const CRITERIA_KEYS = ['price', 'battery', 'camera_score', 'antutu', 'storage', 'weight', 'charging', 'screen_ratio'] as const;

const SPEC_FIELD_MAP: Record<string, keyof Smartphone['specs']> = {
  price: 'price',
  battery: 'battery_mah',
  camera_score: 'camera_score',
  antutu: 'antutu_score',
  storage: 'storage_gb',
  weight: 'weight_g',
  charging: 'charging_watts',
  screen_ratio: 'screen_ratio',
};

const BAR_COLORS = ['#06b6d4', '#22d3ee', '#0891b2'];

const RAW_SPECS = [
  { criterion: 'price', field: 'price', unit: 'TRY' },
  { criterion: 'battery', field: 'battery_mah', unit: 'mAh' },
  { criterion: 'camera_score', field: 'camera_score', unit: 'points' },
  { criterion: 'antutu', field: 'antutu_score', unit: 'points' },
  { criterion: 'storage', field: 'storage_gb', unit: 'GB' },
  { criterion: 'weight', field: 'weight_g', unit: 'g' },
  { criterion: 'charging', field: 'charging_watts', unit: 'W' },
  { criterion: 'screen_ratio', field: 'screen_ratio', unit: 'ratio' },
] as const;

interface Props {
  rankingData: RankingResponse | null;
}

function balancedRankings(phones: Smartphone[]): RankingEntry[] {
  const min: Record<string, number> = {};
  const max: Record<string, number> = {};
  for (const key of CRITERIA_KEYS) {
    const field = SPEC_FIELD_MAP[key];
    const vals = phones.map((p) => p.specs[field] ?? 0);
    min[key] = Math.min(...vals);
    max[key] = Math.max(...vals);
  }
  const entries: RankingEntry[] = phones.map((p) => {
    const weighted_normalized: Record<string, number> = {};
    let total = 0;
    for (const key of CRITERIA_KEYS) {
      const field = SPEC_FIELD_MAP[key];
      const val = p.specs[field] ?? 0;
      const range = max[key] - min[key] || 1;
      const norm = CRITERIA_DIRECTIONS[key] === 'min'
        ? (max[key] - val) / range
        : (val - min[key]) / range;
      const contribution = norm / CRITERIA_KEYS.length;
      weighted_normalized[key] = contribution;
      total += contribution;
    }
    return {
      id: p.id,
      model_name: p.model_name,
      brand: p.brand,
      score: total * 100,
      rank: 0,
      closeness_coefficient: total,
      s_plus: 0,
      s_minus: 0,
      weighted_normalized,
    };
  });
  entries.sort((a, b) => b.score - a.score);
  entries.forEach((e, i) => { e.rank = i + 1; });
  return entries;
}

export default function ComparePage({ rankingData }: Props) {
  const [phones, setPhones] = useState<Smartphone[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  useEffect(() => {
    getSmartphones()
      .then((response) => {
        setPhones(response.smartphones);
        if (!rankingData) {
          setSelectedIds(response.smartphones.slice(0, 4).map((p) => p.id));
        }
      })
      .catch(() => {});
  }, [rankingData]);

  const displayData = useMemo(() => {
    if (rankingData && rankingData.rankings.length >= 3) {
      return {
        rankings: rankingData.rankings,
        criteria_directions: rankingData.criteria_directions,
        ranking_id: rankingData.ranking_id,
      };
    }
    if (phones.length === 0) return null;
    return {
      rankings: balancedRankings(phones),
      criteria_directions: CRITERIA_DIRECTIONS,
      ranking_id: null,
    };
  }, [rankingData, phones]);

  const phoneMap = useMemo(
    () => new Map(phones.map((phone) => [phone.id, phone])),
    [phones],
  );

  if (!displayData) {
    return (
      <div className="page-header">
        <h1>Compare <span className="gradient-text">Smartphones</span></h1>
        <p>Loading available smartphones...</p>
      </div>
    );
  }

  const directions = displayData.criteria_directions;
  const selected = displayData.rankings.filter((entry) => selectedIds.includes(entry.id));
  const criteria = selected.length > 0
    ? Object.keys(selected[0]?.weighted_normalized ?? {})
    : [];

  const chartData = selected.map((r) => ({
    name: r.model_name.length > 14 ? r.model_name.slice(0, 14) + '…' : r.model_name,
    score: +r.score.toFixed(1),
  }));

  return (
    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
      <div className="page-header">
        <h1>Compare <span className="gradient-text">Smartphones</span></h1>
        <p>Select two to four phones and compare raw specifications separately from ranking contribution.</p>
      </div>

      <div className="card-static compare-selector">
        {displayData.rankings.map((entry) => {
          const checked = selectedIds.includes(entry.id);
          return (
            <label key={entry.id}>
              <input
                type="checkbox"
                checked={checked}
                disabled={!checked && selectedIds.length >= 4}
                onChange={() => {
                  setSelectedIds((current) => {
                    if (current.includes(entry.id)) {
                      return current.length > 2
                        ? current.filter((id) => id !== entry.id)
                        : current;
                    }
                    return [...current, entry.id];
                  });
                }}
              />
              {entry.model_name}
            </label>
          );
        })}
      </div>

      {/* Cards */}
      <div className="compare-grid">
        {selected.map((r, i) => (
          <motion.div
            key={r.id}
            className={`card compare-card${i === 0 ? ' winner' : ''}`}
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.15 }}
          >
            {i === 0 && <div className="compare-winner-badge">Best Match</div>}
            <div className="compare-rank gradient-text">#{r.rank}</div>
            <div className="compare-phone-name">{r.model_name}</div>
            <div className="compare-brand">{r.brand}</div>
            <div className="compare-score">{r.score.toFixed(1)}</div>
            <div className="compare-score-label">/ 100</div>
          </motion.div>
        ))}
      </div>

      <div className="card-static compare-criteria-wrapper">
        <h3>Raw Specifications</h3>
        <table className="compare-criteria-table">
          <thead>
            <tr>
              <th>Criterion</th>
              {selected.map((entry) => <th key={entry.id}>{entry.model_name}</th>)}
            </tr>
          </thead>
          <tbody>
            {RAW_SPECS.map((spec) => {
              const values = selected.map((entry) => {
                const phone = phoneMap.get(entry.id);
                return Number(phone?.specs[spec.field] ?? 0);
              });
              const direction = directions[spec.criterion];
              const best = direction === 'min' ? Math.min(...values) : Math.max(...values);
              return (
                <tr key={spec.criterion}>
                  <td>
                    {CRITERIA_LABELS[spec.criterion]} ({direction === 'min' ? 'lower is better' : 'higher is better'})
                  </td>
                  {values.map((value, index) => (
                    <td
                      key={selected[index].id}
                      className={value === best ? 'winner-cell' : ''}
                    >
                      {value.toLocaleString()} {spec.unit}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Ranking contribution comparison */}
      <div className="card-static compare-criteria-wrapper">
        <h3>Weighted Ranking Contribution</h3>
        <table className="compare-criteria-table">
          <thead>
            <tr>
              <th>Criterion</th>
              {selected.map((r) => (
                <th key={r.id}>{r.model_name}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {criteria.map((key) => {
              const vals = selected.map((r) => r.weighted_normalized[key] || 0);
              const maxVal = Math.max(...vals);
              return (
                <tr key={key}>
                  <td style={{ textAlign: 'left', fontWeight: 600 }}>
                    {CRITERIA_LABELS[key] || key}
                  </td>
                  {vals.map((v, i) => (
                    <td
                      key={selected[i].id}
                      className={v === maxVal && maxVal > 0 ? 'winner-cell' : ''}
                    >
                      {v.toFixed(4)}
                      {v === maxVal && maxVal > 0 && ' *'}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Bar chart */}
      <div className="card-static compare-chart-container">
        <h4 className="compare-chart-title">Overall Score Comparison</h4>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={chartData} barSize={50}>
            <XAxis dataKey="name" tick={{ fill: '#94a3b8', fontSize: 12 }} />
            <YAxis domain={[0, 100]} tick={{ fill: '#94a3b8', fontSize: 12 }} />
            <Tooltip
              contentStyle={{ background: '#1a1f2e', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, color: '#f8fafc' }}
            />
            <Bar dataKey="score" radius={[6, 6, 0, 0]}>
              {chartData.map((_, i) => (
                <Cell key={i} fill={BAR_COLORS[i]} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="action-row">
        {displayData.ranking_id ? (
          <>
            <Link to={`/analyses/${displayData.ranking_id}/results`} className="btn btn-secondary">Back to Result</Link>
            <Link to={`/analyses/${displayData.ranking_id}/explain`} className="btn btn-primary">AI Explanation</Link>
          </>
        ) : (
          <Link to="/preferences" className="btn btn-primary">Run Analysis</Link>
        )}
      </div>
    </motion.div>
  );
}
