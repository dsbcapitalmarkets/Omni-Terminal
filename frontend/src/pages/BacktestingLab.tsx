import { useMemo, useState } from "react";
import {
  Activity,
  AlertCircle,
  BarChart3,
  BookOpen,
  Check,
  ChevronRight,
  CircleHelp,
  Clock3,
  FlaskConical,
  Gauge,
  Play,
  Settings2,
  ShieldCheck,
  SlidersHorizontal,
  Target,
  TrendingUp,
  Zap,
} from "lucide-react";

type Tab =
  | "Overview"
  | "Strategy Builder"
  | "Backtest"
  | "Analytics"
  | "Robustness"
  | "Research";

type StrategyConfig = {
  name: string;
  strategyType: string;
  exchange: string;
  universe: string;
  benchmark: string;
  timeframe: string;
  startDate: string;
  endDate: string;
  initialCapital: string;
  rebalance: string;
  maxPositions: string;
  positionSizing: string;
  transactionCost: string;
  slippage: string;
  stopLoss: string;
  maxExposure: string;
};

const initialConfig: StrategyConfig = {
  name: "Multi-factor momentum",
  strategyType: "Multi-factor",
  exchange: "NSE",
  universe: "NIFTY 500",
  benchmark: "NIFTY 50",
  timeframe: "Daily",
  startDate: "2018-01-01",
  endDate: "2026-12-01",
  initialCapital: "1000000",
  rebalance: "Monthly",
  maxPositions: "20",
  positionSizing: "Equal weight",
  transactionCost: "0.10",
  slippage: "0.05",
  stopLoss: "None",
  maxExposure: "100",
};

const tabs: { label: Tab; icon: typeof Activity }[] = [
  { label: "Overview", icon: BarChart3 },
  { label: "Strategy Builder", icon: SlidersHorizontal },
  { label: "Backtest", icon: Play },
  { label: "Analytics", icon: Activity },
  { label: "Robustness", icon: ShieldCheck },
  { label: "Research", icon: BookOpen },
];

const inputClass =
  "mt-1.5 w-full rounded-lg border border-slate-700 bg-[#0b111c] px-3 py-2.5 text-sm text-slate-200 outline-none transition placeholder:text-slate-600 focus:border-cyan-500";

const labelClass = "text-xs font-medium text-slate-400";

function Field({
  label,
  value,
  onChange,
  type = "text",
  options,
  hint,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  type?: "text" | "number" | "date";
  options?: string[];
  hint?: string;
}) {
  return (
    <label className="block">
      <span className={labelClass}>{label}</span>
      {options ? (
        <select
          className={inputClass}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        >
          {options.map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </select>
      ) : (
        <input
          className={inputClass}
          type={type}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      )}
      {hint && <span className="mt-1 block text-[11px] text-slate-500">{hint}</span>}
    </label>
  );
}

function SectionTitle({
  title,
  description,
}: {
  title: string;
  description?: string;
}) {
  return (
    <div className="mb-4">
      <h3 className="text-sm font-semibold text-slate-200">{title}</h3>
      {description && (
        <p className="mt-1 text-xs text-slate-500">{description}</p>
      )}
    </div>
  );
}

function EmptyState({
  icon: Icon,
  title,
  description,
}: {
  icon: typeof Activity;
  title: string;
  description: string;
}) {
  return (
    <div className="flex min-h-[280px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-700 bg-[#0b111c]/60 px-6 py-10 text-center">
      <div className="mb-4 rounded-xl border border-slate-700 bg-slate-900 p-3">
        <Icon size={22} className="text-cyan-400" />
      </div>
      <h3 className="text-sm font-semibold text-slate-200">{title}</h3>
      <p className="mt-2 max-w-md text-xs leading-5 text-slate-500">
        {description}
      </p>
    </div>
  );
}

function MetricPlaceholder({ label }: { label: string }) {
  return (
    <div className="rounded-xl border border-slate-800 bg-[#0c121d] p-4">
      <p className="text-xs text-slate-500">{label}</p>
      <p className="mt-3 text-xl font-semibold text-slate-600">—</p>
      <p className="mt-1 text-[11px] text-slate-600">No backtest run</p>
    </div>
  );
}

export default function BacktestingLab() {
  const [activeTab, setActiveTab] = useState<Tab>("Overview");
  const [config, setConfig] = useState<StrategyConfig>(initialConfig);
  const [validation, setValidation] = useState<string[]>([]);
  const [validated, setValidated] = useState(false);

  const updateConfig = (key: keyof StrategyConfig, value: string) => {
    setConfig((current) => ({ ...current, [key]: value }));
    setValidated(false);
    setValidation([]);
  };

  const checks = useMemo(() => {
    const errors: string[] = [];

    if (!config.name.trim()) errors.push("Enter a strategy name.");
    if (!config.startDate || !config.endDate) {
      errors.push("Select both backtest dates.");
    } else if (config.startDate >= config.endDate) {
      errors.push("End date must be after start date.");
    }

    const capital = Number(config.initialCapital);
    if (!Number.isFinite(capital) || capital <= 0) {
      errors.push("Initial capital must be greater than zero.");
    }

    const positions = Number(config.maxPositions);
    if (!Number.isInteger(positions) || positions < 1) {
      errors.push("Maximum positions must be a positive whole number.");
    }

    const transactionCost = Number(config.transactionCost);
    const slippage = Number(config.slippage);
    const exposure = Number(config.maxExposure);

    if (!Number.isFinite(transactionCost) || transactionCost < 0) {
      errors.push("Transaction cost cannot be negative.");
    }
    if (!Number.isFinite(slippage) || slippage < 0) {
      errors.push("Slippage cannot be negative.");
    }
    if (!Number.isFinite(exposure) || exposure <= 0 || exposure > 100) {
      errors.push("Maximum exposure must be between 1 and 100%.");
    }

    return errors;
  }, [config]);

  const validateConfig = () => {
    setValidation(checks);
    setValidated(true);
  };

  const switchTab = (tab: Tab) => {
    setActiveTab(tab);
    setValidation([]);
    setValidated(false);
  };

  return (
    <div className="mx-auto max-w-[1600px] space-y-6">
      {/* Page heading */}
      <div className="flex flex-col justify-between gap-4 xl:flex-row xl:items-end">
        <div>
          <div className="mb-2 flex items-center gap-2 text-xs text-cyan-400">
            <FlaskConical size={14} />
            QUANTITATIVE RESEARCH
          </div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-100">
            Backtesting Lab
          </h2>
          <p className="mt-1 max-w-2xl text-sm text-slate-500">
            Design, test and evaluate systematic trading strategies on
            historical Indian equity market data.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-2 rounded-lg border border-amber-500/20 bg-amber-500/5 px-3 py-2 text-xs text-amber-300">
            <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
            Backtest engine not connected
          </span>
          <span className="inline-flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-xs text-slate-400">
            <Clock3 size={13} />
            EOD research mode
          </span>
        </div>
      </div>

      {/* Navigation tabs */}
      <div className="overflow-x-auto border-b border-slate-800">
        <div className="flex min-w-max gap-1">
          {tabs.map(({ label, icon: Icon }) => {
            const active = activeTab === label;
            return (
              <button
                key={label}
                onClick={() => switchTab(label)}
                className={`flex items-center gap-2 border-b-2 px-3 py-3 text-xs font-medium transition ${
                  active
                    ? "border-cyan-400 text-cyan-400"
                    : "border-transparent text-slate-500 hover:text-slate-200"
                }`}
              >
                <Icon size={15} />
                {label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Overview */}
      {activeTab === "Overview" && (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <MetricPlaceholder label="Total backtests" />
            <MetricPlaceholder label="Best strategy CAGR" />
            <MetricPlaceholder label="Best Sharpe ratio" />
            <MetricPlaceholder label="Strategies under test" />
          </div>

          <div className="grid gap-5 xl:grid-cols-[1.5fr_1fr]">
            <section className="rounded-xl border border-slate-800 bg-[#0c121d] p-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h3 className="text-sm font-semibold text-slate-200">
                    Research workspace
                  </h3>
                  <p className="mt-1 text-xs text-slate-500">
                    Start with a hypothesis, define rules, then test it.
                  </p>
                </div>
                <div className="rounded-lg bg-cyan-400/10 p-2 text-cyan-400">
                  <FlaskConical size={18} />
                </div>
              </div>

              <div className="mt-6 grid gap-3 sm:grid-cols-3">
                {[
                  {
                    number: "01",
                    title: "Define",
                    text: "Choose a strategy, universe, timeframe and trading rules.",
                  },
                  {
                    number: "02",
                    title: "Test",
                    text: "Run historical simulations with realistic trading costs.",
                  },
                  {
                    number: "03",
                    title: "Evaluate",
                    text: "Inspect returns, drawdowns, risk and robustness.",
                  },
                ].map((step) => (
                  <div
                    key={step.number}
                    className="rounded-lg border border-slate-800 bg-[#0a101a] p-4"
                  >
                    <span className="text-xs font-semibold text-cyan-400">
                      {step.number}
                    </span>
                    <h4 className="mt-3 text-sm font-semibold text-slate-200">
                      {step.title}
                    </h4>
                    <p className="mt-2 text-xs leading-5 text-slate-500">
                      {step.text}
                    </p>
                  </div>
                ))}
              </div>

              <button
                onClick={() => switchTab("Strategy Builder")}
                className="mt-5 inline-flex items-center gap-2 rounded-lg bg-cyan-400 px-4 py-2.5 text-xs font-semibold text-slate-950 transition hover:bg-cyan-300"
              >
                Configure a strategy
                <ChevronRight size={15} />
              </button>
            </section>

            <section className="rounded-xl border border-slate-800 bg-[#0c121d] p-5">
              <SectionTitle
                title="System status"
                description="Current backtesting infrastructure"
              />
              <div className="space-y-4">
                {[
                  ["Frontend workspace", "Available", true],
                  ["Strategy configuration", "Available", true],
                  ["Historical data adapter", "Not connected", false],
                  ["Python backtesting engine", "Not connected", false],
                  ["Results persistence", "Not connected", false],
                ].map(([name, status, ready]) => (
                  <div
                    key={String(name)}
                    className="flex items-center justify-between gap-3 border-b border-slate-800/70 pb-3 last:border-0 last:pb-0"
                  >
                    <span className="text-xs text-slate-400">{name}</span>
                    <span
                      className={`flex items-center gap-1.5 text-[11px] ${
                        ready ? "text-emerald-400" : "text-amber-400"
                      }`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${
                          ready ? "bg-emerald-400" : "bg-amber-400"
                        }`}
                      />
                      {String(status)}
                    </span>
                  </div>
                ))}
              </div>
            </section>
          </div>

          <section className="rounded-xl border border-slate-800 bg-[#0c121d] p-5">
            <SectionTitle
              title="Latest backtest runs"
              description="Completed simulations will be listed here."
            />
            <EmptyState
              icon={BarChart3}
              title="No backtests yet"
              description="Once the Python engine is integrated and a strategy is run, its configuration, execution status and results will appear here."
            />
          </section>
        </div>
      )}

      {/* Strategy Builder */}
      {activeTab === "Strategy Builder" && (
        <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_320px]">
          <div className="space-y-5">
            <section className="rounded-xl border border-slate-800 bg-[#0c121d] p-5">
              <SectionTitle
                title="Strategy definition"
                description="Set the identity and market scope of your strategy."
              />
              <div className="grid gap-4 sm:grid-cols-2">
                <Field
                  label="Strategy name"
                  value={config.name}
                  onChange={(v) => updateConfig("name", v)}
                />
                <Field
                  label="Strategy category"
                  value={config.strategyType}
                  onChange={(v) => updateConfig("strategyType", v)}
                  options={[
                    "Multi-factor",
                    "Momentum",
                    "Mean reversion",
                    "Trend following",
                    "Statistical arbitrage",
                    "Volatility strategy",
                    "Custom rules",
                  ]}
                />
                <Field
                  label="Exchange"
                  value={config.exchange}
                  onChange={(v) => updateConfig("exchange", v)}
                  options={["NSE", "BSE", "NSE + BSE"]}
                />
                <Field
                  label="Universe"
                  value={config.universe}
                  onChange={(v) => updateConfig("universe", v)}
                  options={[
                    "NIFTY 50",
                    "NIFTY 100",
                    "NIFTY 200",
                    "NIFTY 500",
                    "All listed equities",
                    "Custom universe",
                  ]}
                />
                <Field
                  label="Benchmark"
                  value={config.benchmark}
                  onChange={(v) => updateConfig("benchmark", v)}
                  options={["NIFTY 50", "NIFTY 100", "NIFTY 500", "BSE 500"]}
                />
                <Field
                  label="Data frequency"
                  value={config.timeframe}
                  onChange={(v) => updateConfig("timeframe", v)}
                  options={["Daily", "Weekly", "Monthly"]}
                />
              </div>
            </section>

            <section className="rounded-xl border border-slate-800 bg-[#0c121d] p-5">
              <SectionTitle
                title="Backtest period"
                description="Define the historical evaluation window."
              />
              <div className="grid gap-4 sm:grid-cols-2">
                <Field
                  label="Start date"
                  type="date"
                  value={config.startDate}
                  onChange={(v) => updateConfig("startDate", v)}
                />
                <Field
                  label="End date"
                  type="date"
                  value={config.endDate}
                  onChange={(v) => updateConfig("endDate", v)}
                />
              </div>
            </section>

            <section className="rounded-xl border border-slate-800 bg-[#0c121d] p-5">
              <SectionTitle
                title="Portfolio and execution"
                description="Define capital allocation and trading assumptions."
              />
              <div className="grid gap-4 sm:grid-cols-2">
                <Field
                  label="Initial capital (₹)"
                  value={config.initialCapital}
                  onChange={(v) => updateConfig("initialCapital", v)}
                  type="number"
                />
                <Field
                  label="Rebalance frequency"
                  value={config.rebalance}
                  onChange={(v) => updateConfig("rebalance", v)}
                  options={["Daily", "Weekly", "Monthly", "Quarterly"]}
                />
                <Field
                  label="Maximum positions"
                  value={config.maxPositions}
                  onChange={(v) => updateConfig("maxPositions", v)}
                  type="number"
                />
                <Field
                  label="Position sizing"
                  value={config.positionSizing}
                  onChange={(v) => updateConfig("positionSizing", v)}
                  options={[
                    "Equal weight",
                    "Volatility weighted",
                    "Score weighted",
                    "Custom",
                  ]}
                />
                <Field
                  label="Transaction cost (%)"
                  value={config.transactionCost}
                  onChange={(v) => updateConfig("transactionCost", v)}
                  type="number"
                  hint="Combined estimated cost per transaction."
                />
                <Field
                  label="Slippage (%)"
                  value={config.slippage}
                  onChange={(v) => updateConfig("slippage", v)}
                  type="number"
                />
                <Field
                  label="Stop loss"
                  value={config.stopLoss}
                  onChange={(v) => updateConfig("stopLoss", v)}
                  options={["None", "2%", "3%", "5%", "8%", "10%", "Custom"]}
                />
                <Field
                  label="Maximum portfolio exposure (%)"
                  value={config.maxExposure}
                  onChange={(v) => updateConfig("maxExposure", v)}
                  type="number"
                />
              </div>
            </section>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <button
                onClick={() => {
                  setConfig(initialConfig);
                  setValidation([]);
                  setValidated(false);
                }}
                className="rounded-lg border border-slate-700 px-4 py-2.5 text-xs font-medium text-slate-400 transition hover:border-slate-500 hover:text-slate-200"
              >
                Reset to defaults
              </button>
              <button
                onClick={validateConfig}
                className="inline-flex items-center gap-2 rounded-lg bg-cyan-400 px-4 py-2.5 text-xs font-semibold text-slate-950 transition hover:bg-cyan-300"
              >
                <Check size={15} />
                Validate configuration
              </button>
            </div>

            {validated && (
              <div
                className={`rounded-lg border p-4 ${
                  validation.length
                    ? "border-rose-500/30 bg-rose-500/5"
                    : "border-emerald-500/30 bg-emerald-500/5"
                }`}
              >
                <div className="flex items-center gap-2 text-sm font-semibold">
                  {validation.length ? (
                    <AlertCircle size={16} className="text-rose-400" />
                  ) : (
                    <Check size={16} className="text-emerald-400" />
                  )}
                  {validation.length
                    ? "Configuration needs attention"
                    : "Configuration checks passed"}
                </div>
                {validation.length > 0 && (
                  <ul className="mt-2 list-inside list-disc space-y-1 text-xs text-rose-300">
                    {validation.map((error) => (
                      <li key={error}>{error}</li>
                    ))}
                  </ul>
                )}
                {!validation.length && (
                  <p className="mt-1 text-xs text-slate-400">
                    The inputs pass basic frontend validation. This does not
                    yet verify data availability or execute a backtest.
                  </p>
                )}
              </div>
            )}
          </div>

          <aside className="space-y-4">
            <section className="rounded-xl border border-slate-800 bg-[#0c121d] p-5">
              <div className="flex items-center gap-2">
                <Settings2 size={16} className="text-cyan-400" />
                <h3 className="text-sm font-semibold text-slate-200">
                  Configuration summary
                </h3>
              </div>
              <div className="mt-4 space-y-3 text-xs">
                {[
                  ["Strategy", config.strategyType],
                  ["Universe", config.universe],
                  ["Exchange", config.exchange],
                  ["Frequency", config.timeframe],
                  ["Benchmark", config.benchmark],
                  ["Rebalance", config.rebalance],
                  ["Positions", config.maxPositions],
                  ["Capital", `₹${Number(config.initialCapital || 0).toLocaleString("en-IN")}`],
                ].map(([key, value]) => (
                  <div key={key} className="flex justify-between gap-3">
                    <span className="text-slate-500">{key}</span>
                    <span className="text-right text-slate-300">{value}</span>
                  </div>
                ))}
              </div>
            </section>

            <section className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">
              <div className="flex items-center gap-2 text-xs font-semibold text-amber-300">
                <AlertCircle size={15} />
                Execution unavailable
              </div>
              <p className="mt-2 text-xs leading-5 text-slate-400">
                Strategy settings can be configured and validated here.
                Running simulations will be enabled after the backend engine
                and historical data adapter are connected.
              </p>
            </section>
          </aside>
        </div>
      )}

      {/* Backtest */}
      {activeTab === "Backtest" && (
        <div className="space-y-5">
          <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <MetricPlaceholder label="CAGR" />
            <MetricPlaceholder label="Sharpe ratio" />
            <MetricPlaceholder label="Maximum drawdown" />
            <MetricPlaceholder label="Total trades" />
          </section>
          <EmptyState
            icon={Play}
            title="Backtest execution is not connected"
            description="This section will show the run configuration, execution progress, equity curve and trade log once the Python backtesting engine is integrated with the frontend."
          />
        </div>
      )}

      {/* Analytics */}
      {activeTab === "Analytics" && (
        <div className="space-y-5">
          <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <MetricPlaceholder label="CAGR" />
            <MetricPlaceholder label="Volatility" />
            <MetricPlaceholder label="Sortino ratio" />
            <MetricPlaceholder label="Calmar ratio" />
          </section>
          <div className="grid gap-5 xl:grid-cols-2">
            <section className="rounded-xl border border-slate-800 bg-[#0c121d] p-5">
              <SectionTitle title="Equity curve" description="Portfolio value over time" />
              <EmptyState
                icon={TrendingUp}
                title="No equity series available"
                description="The equity curve will be plotted from actual backtest output."
              />
            </section>
            <section className="rounded-xl border border-slate-800 bg-[#0c121d] p-5">
              <SectionTitle title="Drawdown analysis" description="Peak-to-trough portfolio decline" />
              <EmptyState
                icon={Activity}
                title="No drawdown series available"
                description="Drawdown statistics and the underwater curve will appear after a completed run."
              />
            </section>
          </div>
          <section className="rounded-xl border border-slate-800 bg-[#0c121d] p-5">
            <SectionTitle title="Performance breakdown" />
            <EmptyState
              icon={BarChart3}
              title="Analytics will appear here"
              description="Monthly returns, annual returns, benchmark comparison, exposure, turnover and trade-level statistics will be calculated from actual results."
            />
          </section>
        </div>
      )}

      {/* Robustness */}
      {activeTab === "Robustness" && (
        <div className="space-y-5">
          <section className="rounded-xl border border-slate-800 bg-[#0c121d] p-5">
            <SectionTitle
              title="Robustness testing"
              description="Evaluate whether a strategy survives changes in assumptions and market conditions."
            />
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {[
                {
                  icon: SlidersHorizontal,
                  title: "Parameter sensitivity",
                  text: "Test whether results depend excessively on a narrow set of parameter values.",
                },
                {
                  icon: Clock3,
                  title: "Walk-forward analysis",
                  text: "Evaluate strategy performance across sequential train and test windows.",
                },
                {
                  icon: Target,
                  title: "Out-of-sample testing",
                  text: "Separate strategy development data from unseen evaluation periods.",
                },
                {
                  icon: Zap,
                  title: "Transaction cost stress",
                  text: "Measure how higher costs and slippage affect strategy viability.",
                },
                {
                  icon: Gauge,
                  title: "Regime analysis",
                  text: "Compare behaviour across different market environments.",
                },
                {
                  icon: ShieldCheck,
                  title: "Monte Carlo analysis",
                  text: "Assess the distribution of possible outcomes under resampled trade sequences.",
                },
              ].map(({ icon: Icon, title, text }) => (
                <div
                  key={title}
                  className="rounded-lg border border-slate-800 bg-[#0a101a] p-4"
                >
                  <Icon size={18} className="text-cyan-400" />
                  <h4 className="mt-3 text-sm font-semibold text-slate-200">
                    {title}
                  </h4>
                  <p className="mt-2 text-xs leading-5 text-slate-500">
                    {text}
                  </p>
                </div>
              ))}
            </div>
          </section>
          <EmptyState
            icon={ShieldCheck}
            title="No robustness tests executed"
            description="These tests will be available when the backtesting engine supports repeated simulations and out-of-sample evaluation."
          />
        </div>
      )}

      {/* Research */}
      {activeTab === "Research" && (
        <div className="space-y-5">
          <section className="rounded-xl border border-slate-800 bg-[#0c121d] p-5">
            <SectionTitle
              title="Strategy research framework"
              description="A place to define hypotheses before turning them into testable rules."
            />
            <div className="grid gap-3 md:grid-cols-2">
              {[
                {
                  title: "Cross-sectional momentum",
                  tag: "Relative strength",
                  text: "Rank stocks by past returns and periodically hold the strongest candidates. Investigate lookback periods, skip periods and turnover.",
                },
                {
                  title: "Time-series momentum",
                  tag: "Trend persistence",
                  text: "Evaluate whether an asset's own past return helps determine its direction or exposure.",
                },
                {
                  title: "Mean reversion",
                  tag: "Reversal",
                  text: "Test whether unusually large short-term deviations tend to reverse after accounting for costs and liquidity.",
                },
                {
                  title: "Volatility management",
                  tag: "Risk overlay",
                  text: "Scale portfolio exposure using realised volatility or a defined risk budget.",
                },
                {
                  title: "Quality and value",
                  tag: "Fundamental factors",
                  text: "Combine financial quality and valuation measures, with point-in-time data to avoid look-ahead bias.",
                },
                {
                  title: "Market regime filter",
                  tag: "Portfolio overlay",
                  text: "Test whether market trend, breadth or volatility conditions improve risk-adjusted portfolio behaviour.",
                },
              ].map((item) => (
                <div
                  key={item.title}
                  className="rounded-lg border border-slate-800 bg-[#0a101a] p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h4 className="text-sm font-semibold text-slate-200">
                      {item.title}
                    </h4>
                    <span className="rounded-md border border-cyan-500/20 bg-cyan-500/5 px-2 py-1 text-[10px] text-cyan-300">
                      {item.tag}
                    </span>
                  </div>
                  <p className="mt-3 text-xs leading-5 text-slate-500">
                    {item.text}
                  </p>
                </div>
              ))}
            </div>
          </section>
          <div className="flex items-start gap-3 rounded-xl border border-slate-800 bg-[#0c121d] p-4">
            <CircleHelp size={17} className="mt-0.5 shrink-0 text-cyan-400" />
            <p className="text-xs leading-5 text-slate-500">
              Research ideas are hypotheses, not validated strategies. Each
              should be specified precisely and tested with point-in-time data,
              realistic execution costs and out-of-sample validation before
              drawing conclusions.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}