import { CLASSIFIER_LABELS, type ClassifierName } from "../../lib/classifiers";
import { formatDate, formatMetricPercent, formatPrice } from "../../lib/format";
import type { WorkbenchForecast } from "../../types/api";
import { TableFrame } from "../TableFrame";
import { FORECAST_MODELS, selectedPrice } from "./models";

function signedPercent(value: number | null) {
  if (value == null) return "—";
  return `${value >= 0 ? "+" : ""}${new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 }).format(value)}%`;
}

interface ForecastPriceTableProps {
  forecasts: WorkbenchForecast[];
  activeModel: ClassifierName;
  runModel: string;
  showAll: boolean;
}

export function ForecastPriceTable({ forecasts, activeModel, runModel, showAll }: ForecastPriceTableProps) {
  return (
      <TableFrame className="forecast-price-table-wrap" label={`Giá dự báo 5 phiên · ${showAll ? "cả ba mô hình" : CLASSIFIER_LABELS[activeModel]}`}>
        <table className="forecast-price-table">
          <caption>Giá dự báo 5 phiên · đơn vị USD/thùng</caption>
          <thead>
            <tr><th>Phiên</th><th>Ngày</th>{(showAll ? FORECAST_MODELS : [activeModel]).map((model) => <th key={model}>{CLASSIFIER_LABELS[model]}</th>)}<th>Khoảng 80% ({CLASSIFIER_LABELS[activeModel]})</th><th>Xác suất tăng</th></tr>
          </thead>
          <tbody>
            {forecasts.map((forecast) => {
              const detail = selectedPrice(forecast, activeModel, runModel);
              const probability = detail?.probabilityUp ?? forecast.modelProbabilities[activeModel] ?? null;
              return (
                <tr key={forecast.horizon}>
                  <th scope="row">T+{forecast.horizon}</th>
                  <td>{formatDate(forecast.forecastDate)}</td>
                  {(showAll ? FORECAST_MODELS : [activeModel]).map((model) => {
                    const modelDetail = selectedPrice(forecast, model, runModel);
                    return <td key={model}><strong>{modelDetail?.predictedPrice == null ? "—" : formatPrice(modelDetail.predictedPrice)}</strong>{modelDetail?.expectedReturnPct != null && <small>{signedPercent(modelDetail.expectedReturnPct)}</small>}</td>;
                  })}
                  <td>{detail?.lower80 == null || detail.upper80 == null ? "—" : `${formatPrice(detail.lower80)} – ${formatPrice(detail.upper80)}`}</td>
                  <td>{probability == null ? "—" : formatMetricPercent(probability)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </TableFrame>
  );
}
