import { Component, Input, computed, signal } from '@angular/core';
import { CommonModule } from '@angular/common';
import { PacingOverview } from '../../models/adpulse.models';

interface ChartCoords {
  x: number;
  yActual: number;
  yIdeal: number;
  hour: number;
  actual: number;
  ideal: number;
}

@Component({
  selector: 'app-pacing-chart',
  standalone: true,
  imports: [CommonModule],
  template: `
    <div class="chart-card">
      <div class="chart-header">
        <div>
          <h3>Spend Pacing: Actual vs Ideal</h3>
          <p class="subtitle">
            Cumulative daily spend compared against linear 24-hour budget pacing
          </p>
        </div>
        @if (pacingData()) {
          <div class="chart-kpis">
            <span class="kpi-pill">
              Actual: <strong>\${{ pacingData()!.total_actual_spend | number : '1.0-0' }}</strong>
            </span>
            <span class="kpi-pill">
              Budget: <strong>\${{ pacingData()!.total_daily_budget | number : '1.0-0' }}</strong>
            </span>
            <span
              class="kpi-pill"
              [class.kpi-danger]="pacingData()!.pacing_ratio > 0.85"
            >
              Pacing: <strong>{{ (pacingData()!.pacing_ratio * 100) | number : '1.1-1' }}%</strong>
            </span>
          </div>
        }
      </div>

      @if (coords().length === 0) {
        <div class="empty-chart">Waiting for hourly metrics...</div>
      } @else {
        <svg
          viewBox="0 0 720 260"
          class="pacing-svg"
          role="img"
          aria-label="Actual vs Ideal Spend Pacing Chart"
        >
          <defs>
            <linearGradient id="actualFill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stop-color="#2563eb" stop-opacity="0.28" />
              <stop offset="100%" stop-color="#2563eb" stop-opacity="0.02" />
            </linearGradient>
          </defs>

          <!-- Horizontal gridlines -->
          @for (tick of yTicks(); track tick.y) {
            <line
              x1="58"
              [attr.y1]="tick.y"
              x2="696"
              [attr.y2]="tick.y"
              stroke="#e2e8f0"
              stroke-dasharray="3 3"
            />
            <text x="50" [attr.y]="tick.y + 4" text-anchor="end" class="axis-label">
              \${{ tick.label }}
            </text>
          }

          <!-- Area under actual spend -->
          <path [attr.d]="actualAreaPath()" fill="url(#actualFill)" />

          <!-- Ideal linear pacing line -->
          <path
            [attr.d]="idealLinePath()"
            fill="none"
            stroke="#64748b"
            stroke-width="2"
            stroke-dasharray="6 4"
          />

          <!-- Actual spend line -->
          <path
            [attr.d]="actualLinePath()"
            fill="none"
            stroke="#2563eb"
            stroke-width="3"
            stroke-linecap="round"
          />

          <!-- Data points -->
          @for (pt of coords(); track pt.hour) {
            <circle
              [attr.cx]="pt.x"
              [attr.cy]="pt.yActual"
              r="4"
              fill="#2563eb"
              stroke="#ffffff"
              stroke-width="1.5"
            >
              <title>
                {{ pt.hour }}:00 UTC — Actual: \${{ pt.actual }} | Ideal: \${{ pt.ideal }}
              </title>
            </circle>
            @if ($index % 2 === 0 || $last) {
              <text [attr.x]="pt.x" y="246" text-anchor="middle" class="axis-label">
                {{ pt.hour }}h
              </text>
            }
          }
        </svg>

        <div class="legend">
          <span class="legend-item">
            <span class="swatch swatch-actual"></span> Actual Cumulative Spend
          </span>
          <span class="legend-item">
            <span class="swatch swatch-ideal"></span> Ideal Linear Pacing
          </span>
        </div>
      }
    </div>
  `,
  styles: [
    `
      .chart-card {
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 12px;
        padding: 1.25rem;
      }
      .chart-header {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        flex-wrap: wrap;
        gap: 0.75rem;
        margin-bottom: 1rem;
      }
      .chart-header h3 {
        margin: 0;
        font-size: 1.05rem;
        color: #0f172a;
      }
      .subtitle {
        margin: 0.25rem 0 0;
        font-size: 0.85rem;
        color: #64748b;
      }
      .chart-kpis {
        display: flex;
        gap: 0.5rem;
        flex-wrap: wrap;
      }
      .kpi-pill {
        background: #f1f5f9;
        color: #334155;
        padding: 0.35rem 0.7rem;
        border-radius: 999px;
        font-size: 0.8rem;
      }
      .kpi-danger {
        background: #fee2e2;
        color: #b91c1c;
      }
      .pacing-svg {
        width: 100%;
        height: auto;
        display: block;
      }
      .axis-label {
        font-size: 11px;
        fill: #64748b;
      }
      .legend {
        display: flex;
        gap: 1.5rem;
        margin-top: 0.5rem;
        font-size: 0.82rem;
        color: #475569;
      }
      .legend-item {
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
      }
      .swatch {
        display: inline-block;
        width: 18px;
        height: 3px;
        border-radius: 2px;
      }
      .swatch-actual {
        background: #2563eb;
      }
      .swatch-ideal {
        border-top: 2px dashed #64748b;
        height: 0;
      }
      .empty-chart {
        padding: 2.5rem;
        text-align: center;
        color: #94a3b8;
      }
    `,
  ],
})
export class PacingChartComponent {
  readonly pacingData = signal<PacingOverview | null>(null);

  @Input()
  set pacing(value: PacingOverview | null) {
    this.pacingData.set(value);
  }

  private readonly padLeft = 64;
  private readonly padRight = 24;
  private readonly padTop = 18;
  private readonly padBottom = 38;
  private readonly width = 720;
  private readonly height = 260;

  readonly maxVal = computed(() => {
    const data = this.pacingData();
    if (!data || data.points.length === 0) return 1000;
    const maxActual = Math.max(...data.points.map((p) => p.actual_cumulative_spend));
    const maxIdeal = Math.max(...data.points.map((p) => p.ideal_cumulative_spend));
    return Math.max(maxActual, maxIdeal, data.total_daily_budget, 100) * 1.08;
  });

  readonly coords = computed<ChartCoords[]>(() => {
    const data = this.pacingData();
    if (!data || data.points.length === 0) return [];
    const pts = data.points;
    const plotW = this.width - this.padLeft - this.padRight;
    const plotH = this.height - this.padTop - this.padBottom;
    const maxY = this.maxVal();

    return pts.map((p, idx) => {
      const x =
        pts.length === 1
          ? this.padLeft + plotW / 2
          : this.padLeft + (idx / (pts.length - 1)) * plotW;
      const yActual = this.padTop + plotH - (p.actual_cumulative_spend / maxY) * plotH;
      const yIdeal = this.padTop + plotH - (p.ideal_cumulative_spend / maxY) * plotH;
      return {
        x: Math.round(x * 10) / 10,
        yActual: Math.round(yActual * 10) / 10,
        yIdeal: Math.round(yIdeal * 10) / 10,
        hour: p.hour_utc,
        actual: p.actual_cumulative_spend,
        ideal: p.ideal_cumulative_spend,
      };
    });
  });

  readonly yTicks = computed(() => {
    const maxY = this.maxVal();
    const plotH = this.height - this.padTop - this.padBottom;
    return [0, 0.25, 0.5, 0.75, 1].map((frac) => ({
      y: Math.round((this.padTop + plotH * (1 - frac)) * 10) / 10,
      label: Math.round(maxY * frac).toLocaleString(),
    }));
  });

  readonly actualLinePath = computed(() => {
    const pts = this.coords();
    if (pts.length === 0) return '';
    return pts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.yActual}`).join(' ');
  });

  readonly idealLinePath = computed(() => {
    const pts = this.coords();
    if (pts.length === 0) return '';
    return pts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.yIdeal}`).join(' ');
  });

  readonly actualAreaPath = computed(() => {
    const pts = this.coords();
    if (pts.length === 0) return '';
    const baseY = this.height - this.padBottom;
    const line = pts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.yActual}`).join(' ');
    return `${line} L ${pts[pts.length - 1].x} ${baseY} L ${pts[0].x} ${baseY} Z`;
  });
}
