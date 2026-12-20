import { useEffect, useState } from "react";
import { Search, CandlestickChart } from "lucide-react";
import { useSearchParams } from "react-router-dom";

import TradingViewChart from "../components/charts/TradingViewChart";

type Exchange = "NSE" | "BSE";

function normalizeSymbol(value: string) {
  let symbol = value.trim().toUpperCase();

  if (symbol.startsWith("NSE:") || symbol.startsWith("BSE:")) {
    symbol = symbol.split(":")[1] ?? "";
  }

  symbol = symbol.replace(/\.(NS|BO)$/i, "");

  return symbol.replace(/[^A-Z0-9&_-]/g, "");
}

export default function MarketCharts() {
  const [searchParams, setSearchParams] = useSearchParams();

  const urlSymbol = normalizeSymbol(
    searchParams.get("symbol") || "RELIANCE",
  );

  const urlExchange = (
    searchParams.get("exchange") || "NSE"
  ).toUpperCase();

  const exchange: Exchange =
    urlExchange === "BSE" ? "BSE" : "NSE";

  const [search, setSearch] = useState(urlSymbol);
  const [selectedExchange, setSelectedExchange] =
    useState<Exchange>(exchange);

  useEffect(() => {
    setSearch(urlSymbol);
    setSelectedExchange(exchange);
  }, [urlSymbol, exchange]);

  const tradingViewSymbol = `${exchange}:${urlSymbol}`;

  const handleSearch = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const normalized = normalizeSymbol(search);

    if (!normalized) return;

    setSearchParams({
      symbol: normalized,
      exchange: selectedExchange,
    });
  };

  return (
    <div className="space-y-6">
      <div>
        <p className="mb-1 text-xs font-medium uppercase tracking-widest text-cyan-400">
          Market Analysis
        </p>

        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 className="text-3xl font-bold tracking-tight text-white">
              Market Charts
            </h2>

            <p className="mt-2 text-sm text-slate-500">
              Historical price action and technical chart analysis
            </p>
          </div>

          <div className="flex items-center gap-2 text-xs text-slate-500">
            <CandlestickChart size={16} className="text-cyan-400" />
            TradingView Advanced Chart
          </div>
        </div>
      </div>

      <section className="rounded-xl border border-slate-800 bg-[#0c1018] p-4">
        <form
          onSubmit={handleSearch}
          className="flex flex-wrap items-center gap-3"
        >
          <div className="flex min-w-[220px] flex-1 items-center gap-2 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2.5">
            <Search size={16} className="text-slate-500" />

            <input
              type="text"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Enter stock symbol e.g. RELIANCE"
              className="w-full bg-transparent text-sm text-slate-200 outline-none placeholder:text-slate-600"
            />
          </div>

          <select
            value={selectedExchange}
            onChange={(event) =>
              setSelectedExchange(event.target.value as Exchange)
            }
            className="rounded-lg border border-slate-700 bg-slate-900 px-4 py-2.5 text-sm text-slate-200 outline-none"
          >
            <option value="NSE">NSE</option>
            <option value="BSE">BSE</option>
          </select>

          <button
            type="submit"
            className="rounded-lg bg-cyan-400 px-5 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-cyan-300"
          >
            Load Chart
          </button>
        </form>

        <p className="mt-3 text-xs text-slate-500">
          Search using a TradingView-supported NSE or BSE ticker.
        </p>
      </section>

      <section className="overflow-hidden rounded-xl border border-slate-800 bg-[#0c1018] p-2">
        <div className="flex flex-wrap items-center justify-between gap-2 px-3 py-3">
          <div>
            <div className="text-lg font-semibold text-white">
              {urlSymbol}
            </div>

            <div className="mt-1 text-xs text-slate-500">
              {exchange} · Daily timeframe
            </div>
          </div>

          <div className="rounded-md border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-cyan-400">
            {tradingViewSymbol}
          </div>
        </div>

        <TradingViewChart
          key={tradingViewSymbol}
          symbol={tradingViewSymbol}
        />
      </section>

      <div className="text-xs leading-5 text-slate-600">
        Charts and market data are provided by TradingView. Availability,
        historical coverage and exchange-specific symbol support depend on
        TradingView's data providers.
      </div>
    </div>
  );
}