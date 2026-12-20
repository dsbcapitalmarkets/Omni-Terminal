import { useNavigate } from "react-router-dom";

interface StockLinkProps {
  symbol: string;
  exchange?: string;
  className?: string;
}

export default function StockLink({
  symbol,
  exchange = "NSE",
  className = "",
}: StockLinkProps) {
  const navigate = useNavigate();

  const handleClick = () => {
    let normalizedSymbol = symbol.trim().toUpperCase();
    let normalizedExchange = exchange.toUpperCase();

    if (normalizedSymbol.endsWith(".NS")) {
      normalizedSymbol = normalizedSymbol.slice(0, -3);
      normalizedExchange = "NSE";
    } else if (normalizedSymbol.endsWith(".BO")) {
      normalizedSymbol = normalizedSymbol.slice(0, -3);
      normalizedExchange = "BSE";
    }

    if (normalizedSymbol.includes(":")) {
      const parts = normalizedSymbol.split(":");
      normalizedExchange = parts[0];
      normalizedSymbol = parts[1] ?? "";
    }

    navigate(
      `/market-charts?symbol=${encodeURIComponent(normalizedSymbol)}&exchange=${encodeURIComponent(normalizedExchange)}`,
    );
  };

  return (
    <button
      type="button"
      onClick={handleClick}
      className={`cursor-pointer text-left transition hover:text-cyan-400 hover:underline hover:underline-offset-4 ${className}`}
      title={`Open ${symbol} chart`}
    >
      {symbol}
    </button>
  );
}