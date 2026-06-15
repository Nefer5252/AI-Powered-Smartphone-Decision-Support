import { createContext, useContext, useState, type ReactNode } from 'react';
import type { RankingResponse } from '../types';

interface RankingContextValue {
  rankingData: RankingResponse | null;
  setRankingData: (data: RankingResponse) => void;
}

const RankingContext = createContext<RankingContextValue | null>(null);

export function RankingProvider({ children }: { children: ReactNode }) {
  const [rankingData, setRankingData] = useState<RankingResponse | null>(null);
  return (
    <RankingContext.Provider value={{ rankingData, setRankingData }}>
      {children}
    </RankingContext.Provider>
  );
}

export function useRanking(): RankingContextValue {
  const ctx = useContext(RankingContext);
  if (!ctx) throw new Error('useRanking must be used within RankingProvider');
  return ctx;
}
