import { lazy, Suspense, useEffect, useState } from 'react';
import type { ComponentType } from 'react';
import { Navigate, Routes, Route, useLocation, useParams } from 'react-router-dom';
import { AnimatePresence } from 'framer-motion';

import Layout from './components/Layout';
import ErrorBoundary from './components/ErrorBoundary';
import { getRanking } from './api/client';
import { RankingProvider } from './hooks/RankingContext';
import type { RankingResponse } from './types';

const LandingPage = lazy(() => import('./pages/LandingPage'));
const IdentifyPage = lazy(() => import('./pages/IdentifyPage'));
const PreferencesPage = lazy(() => import('./pages/PreferencesPage'));
const ResultPage = lazy(() => import('./pages/ResultPage'));
const RankingsPage = lazy(() => import('./pages/RankingsPage'));
const ComparePage = lazy(() => import('./pages/ComparePage'));
const ExplainPage = lazy(() => import('./pages/ExplainPage'));
const ChatbotPage = lazy(() => import('./pages/ChatbotPage'));
const ModelPerformancePage = lazy(() => import('./pages/ModelPerformancePage'));
const SmartphonesPage = lazy(() => import('./pages/SmartphonesPage'));
const SmartphoneDetailPage = lazy(() => import('./pages/SmartphoneDetailPage'));

type AnalysisPageComponent = ComponentType<{ rankingData: RankingResponse | null }>;

function AnalysisRoute({ page: Page }: { page: AnalysisPageComponent }) {
  const { rankingId } = useParams();
  const [rankingData, setRankingData] = useState<RankingResponse | null>(null);
  const [state, setState] = useState<'loading' | 'ready' | 'missing'>('loading');

  useEffect(() => {
    if (!rankingId) {
      setState('missing');
      return;
    }
    getRanking(rankingId)
      .then((ranking) => {
        setRankingData(ranking);
        setState('ready');
      })
      .catch(() => setState('missing'));
  }, [rankingId]);

  if (state === 'loading') return <div className="page-header"><p>Loading analysis...</p></div>;
  if (state === 'missing') {
    return <div className="page-header"><h1>Analysis Not Found</h1><p>It may have been deleted.</p></div>;
  }
  return <Page rankingData={rankingData} />;
}

function LatestAnalysisRedirect() {
  const latestId = localStorage.getItem('latestRankingId');
  return <Navigate replace to={latestId ? `/analyses/${latestId}/results` : '/'} />;
}

export default function App() {
  const location = useLocation();
  const [, setRankingData] = useState<RankingResponse | null>(null);

  return (
    <RankingProvider>
    <Layout>
      <ErrorBoundary>
        <AnimatePresence mode="wait">
          <Suspense fallback={<div className="page-header" role="status"><p>Loading page...</p></div>}>
            <Routes location={location} key={location.pathname}>
          <Route path="/" element={<LandingPage />} />
          <Route path="/phones" element={<SmartphonesPage />} />
          <Route path="/phones/:id" element={<SmartphoneDetailPage />} />
          <Route path="/identify" element={<IdentifyPage />} />
          <Route
            path="/preferences"
            element={<PreferencesPage onRankingComplete={setRankingData} />}
          />
          <Route path="/results" element={<LatestAnalysisRedirect />} />
          <Route path="/rankings" element={<LatestAnalysisRedirect />} />
          <Route path="/compare" element={<ComparePage rankingData={null} />} />
          <Route path="/chat" element={<ChatbotPage />} />
          <Route path="/explain" element={<LatestAnalysisRedirect />} />
          <Route path="/analyses/:rankingId/results" element={<AnalysisRoute page={ResultPage} />} />
          <Route path="/analyses/:rankingId/rankings" element={<AnalysisRoute page={RankingsPage} />} />
          <Route path="/analyses/:rankingId/compare" element={<AnalysisRoute page={ComparePage} />} />
          <Route path="/analyses/:rankingId/chat" element={<AnalysisRoute page={ChatbotPage} />} />
          <Route path="/analyses/:rankingId/explain" element={<AnalysisRoute page={ExplainPage} />} />
          <Route path="/model-performance" element={<ModelPerformancePage />} />
            </Routes>
          </Suspense>
        </AnimatePresence>
      </ErrorBoundary>
    </Layout>
    </RankingProvider>
  );
}
