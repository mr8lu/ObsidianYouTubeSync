import React, { useEffect, useState } from 'react';
import { useReducedMotion } from 'framer-motion';
import type { DayOfWeekItem, HourlyBucket, MonthlyItem, TopicItem } from '../api';

export function formatHourLabel(hour: number): string {
  const h = ((hour % 24) + 24) % 24;
  if (h === 0) return '12 AM';
  if (h < 12) return `${h} AM`;
  if (h === 12) return '12 PM';
  return `${h - 12} PM`;
}

export const AnimatedNumber: React.FC<{
  value: number;
  decimals?: number;
  suffix?: string;
}> = ({ value, decimals = 0, suffix = '' }) => {
  const prefersReducedMotion = useReducedMotion();
  const [display, setDisplay] = useState<number>(prefersReducedMotion ? value : 0);

  useEffect(() => {
    if (prefersReducedMotion) {
      setDisplay(value);
      return;
    }
    let frameId = 0;
    const duration = 650;
    const startTime = performance.now();
    const tick = (now: number) => {
      const elapsed = Math.min(1, (now - startTime) / duration);
      const eased = 1 - Math.pow(1 - elapsed, 3);
      setDisplay(value * eased);
      if (elapsed < 1) {
        frameId = requestAnimationFrame(tick);
      } else {
        setDisplay(value);
      }
    };
    frameId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frameId);
  }, [value, prefersReducedMotion]);

  const formatted = Number.isFinite(display)
    ? display.toLocaleString(undefined, {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals,
      })
    : '0';

  return (
    <span>
      {formatted}
      {suffix}
    </span>
  );
};

export const EstimatedBadge: React.FC<{ percentEstimated?: number }> = ({
  percentEstimated,
}) => {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <div className="estimated-badge-wrap">
        <button
          type="button"
          className="estimated-badge"
          aria-expanded={open}
          aria-label="Explain how watch minutes are estimated"
          onClick={(e) => {
            e.stopPropagation();
            setOpen((v) => !v);
          }}
        >
          <span>~ Estimated</span>
          <span aria-hidden="true">ⓘ</span>
        </button>
      </div>
      {open && (
        <div
          className="estimated-tooltip"
          role="note"
          onClick={(e) => e.stopPropagation()}
        >
          Google Takeout records when you started each video, not how long you watched.
          We estimate watch time using each video&apos;s duration (capped by the gap to your
          next watch) or a conservative default when duration is unavailable
          {typeof percentEstimated === 'number'
            ? ` (${percentEstimated.toFixed(1)}% fallback-estimated).`
            : '.'}
        </div>
      )}
    </div>
  );
};

export const HourlyHistogramSvg: React.FC<{
  buckets: HourlyBucket[];
  highlightHour?: number;
}> = ({ buckets, highlightHour }) => {
  const data =
    buckets.length === 24
      ? buckets
      : Array.from({ length: 24 }, (_, h) => ({
          hour: h,
          watches: 0,
          minutes: 0,
        }));
  const maxVal = Math.max(1, ...data.map((b) => b.minutes || b.watches));

  return (
    <svg
      viewBox="0 0 360 130"
      width="100%"
      height="130"
      role="img"
      aria-label="Watch activity by hour of day"
    >
      {data.map((b, idx) => {
        const val = b.minutes || b.watches;
        const barH = Math.max(3, Math.round((val / maxVal) * 86));
        const x = 8 + idx * 14.5;
        const y = 100 - barH;
        const isPeak = b.hour === highlightHour && val > 0;
        return (
          <g key={b.hour}>
            <rect
              x={x}
              y={y}
              width={10.5}
              height={barH}
              rx={3}
              fill={isPeak ? '#ffb84d' : 'rgba(255, 255, 255, 0.78)'}
            />
            {idx % 6 === 0 && (
              <text
                x={x + 5}
                y={118}
                textAnchor="middle"
                fill="rgba(255,255,255,0.82)"
                fontSize="10"
                fontWeight="700"
              >
                {b.hour === 0 ? '12a' : b.hour === 12 ? '12p' : b.hour > 12 ? `${b.hour - 12}p` : `${b.hour}a`}
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
};

export const DayOfWeekSvg: React.FC<{ days: DayOfWeekItem[] }> = ({ days }) => {
  const maxVal = Math.max(1, ...days.map((d) => d.minutes || d.watches));
  return (
    <svg
      viewBox="0 0 350 140"
      width="100%"
      height="140"
      role="img"
      aria-label="Watch minutes by day of week"
    >
      {days.map((d, idx) => {
        const val = d.minutes || d.watches;
        const barH = Math.max(4, Math.round((val / maxVal) * 88));
        const x = 16 + idx * 47;
        const y = 104 - barH;
        const isWeekend = d.day === 'Sat' || d.day === 'Sun';
        return (
          <g key={d.day}>
            <rect
              x={x}
              y={y}
              width={32}
              height={barH}
              rx={6}
              fill={isWeekend ? '#2dd4bf' : '#ffffff'}
            />
            <text
              x={x + 16}
              y={124}
              textAnchor="middle"
              fill="rgba(255,255,255,0.9)"
              fontSize="11"
              fontWeight="700"
            >
              {d.day}
            </text>
          </g>
        );
      })}
    </svg>
  );
};

export const MonthlySeriesSvg: React.FC<{ months: MonthlyItem[] }> = ({ months }) => {
  const maxVal = Math.max(1, ...months.map((m) => m.minutes || m.watches));
  return (
    <svg
      viewBox="0 0 360 145"
      width="100%"
      height="145"
      role="img"
      aria-label="Watch minutes by month"
    >
      {months.map((m, idx) => {
        const val = m.minutes || m.watches;
        const barH = Math.max(4, Math.round((val / maxVal) * 92));
        const x = 10 + idx * 28.8;
        const y = 108 - barH;
        return (
          <g key={m.month}>
            <rect
              x={x}
              y={y}
              width={20}
              height={barH}
              rx={5}
              fill="rgba(255,255,255,0.88)"
            />
            <text
              x={x + 10}
              y={126}
              textAnchor="middle"
              fill="rgba(255,255,255,0.85)"
              fontSize="9.5"
              fontWeight="700"
            >
              {m.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
};

const DONUT_COLORS = ['#ff385c', '#ffb84d', '#2dd4bf', '#a78bfa', '#60a5fa', '#f472b6'];

export const DomainDonutSvg: React.FC<{ domains: TopicItem[] }> = ({ domains }) => {
  const top = domains.slice(0, 5);
  const total = Math.max(
    1,
    top.reduce((acc, d) => acc + (d.minutes || d.watches || 1), 0),
  );
  const radius = 38;
  const circumference = 2 * Math.PI * radius;
  let offsetAcc = 0;

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '1rem' }}>
      <svg
        viewBox="0 0 100 100"
        width="96"
        height="96"
        role="img"
        aria-label="Top knowledge domains donut chart"
      >
        <circle
          cx="50"
          cy="50"
          r={radius}
          fill="transparent"
          stroke="rgba(255,255,255,0.15)"
          strokeWidth="14"
        />
        {top.map((d, i) => {
          const val = d.minutes || d.watches || 1;
          const seg = (val / total) * circumference;
          const dashOffset = -offsetAcc;
          offsetAcc += seg;
          return (
            <circle
              key={d.id}
              cx="50"
              cy="50"
              r={radius}
              fill="transparent"
              stroke={DONUT_COLORS[i % DONUT_COLORS.length]}
              strokeWidth="14"
              strokeDasharray={`${seg} ${circumference}`}
              strokeDashoffset={dashOffset}
              transform="rotate(-90 50 50)"
            />
          );
        })}
      </svg>
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: '0.3rem' }}>
        {top.map((d, i) => (
          <div
            key={d.id}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              fontSize: '0.82rem',
              fontWeight: 700,
            }}
          >
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.4rem' }}>
              <span
                style={{
                  width: 10,
                  height: 10,
                  borderRadius: 99,
                  background: DONUT_COLORS[i % DONUT_COLORS.length],
                  display: 'inline-block',
                }}
              />
              {d.label}
            </span>
            <span>{Math.round(d.minutes)}m</span>
          </div>
        ))}
      </div>
    </div>
  );
};
