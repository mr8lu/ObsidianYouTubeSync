import React from 'react';
import type { RecapData } from '../api';
import {
  AnimatedNumber,
  DayOfWeekSvg,
  DomainDonutSvg,
  EstimatedBadge,
  HourlyHistogramSvg,
  MonthlySeriesSvg,
  formatHourLabel,
} from './Charts';
import { DownloadPosterButton } from './DownloadPoster';

export interface StoryCardSlide {
  id: string;
  label: string;
  gradient: string;
  render: () => React.ReactNode;
}

const FUN_GRADIENTS = [
  'linear-gradient(155deg, #1e1b4b 0%, #4338ca 55%, #0f172a 100%)',
  'linear-gradient(155deg, #3b0764 0%, #7e22ce 55%, #1e1b4b 100%)',
  'linear-gradient(155deg, #064e3b 0%, #0f766e 55%, #0f172a 100%)',
  'linear-gradient(155deg, #7c2d12 0%, #c2410c 55%, #1c1917 100%)',
  'linear-gradient(155deg, #701a75 0%, #be185d 55%, #1e1b4b 100%)',
];

export function buildStorySlides(
  recap: RecapData,
  options: {
    isPublic?: boolean;
    ownerLabel?: string;
    onOpenShare?: () => void;
    onOpenDashboard?: () => void;
  } = {},
): StoryCardSlide[] {
  const topChannels = (recap.top_channels || []).slice(0, 5);
  const maxChanMin = Math.max(1, ...topChannels.map((c) => c.minutes || 1));
  const topDomains = (recap.top_domains || []).slice(0, 5);
  const topLeaves = (recap.top_topics || []).slice(0, 5);
  const longestStreak = recap.longest_streak ?? recap.streaks?.longest_streak ?? { length: 0, start: null, end: null };
  const currentStreak = recap.current_streak ?? recap.streaks?.current_streak ?? { length: 0, start: null, end: null };

  const people = (recap.top_entities?.people || []).slice(0, 5);
  const places = (recap.top_entities?.places || []).slice(0, 5);
  const works = (recap.top_entities?.works || []).slice(0, 5);

  const nonPersonalityFunCards = (recap.fun_cards || []).filter((c) => c.id !== 'personality');
  const personalityCard = (recap.fun_cards || []).find((c) => c.id === 'personality');

  const slides: StoryCardSlide[] = [
    {
      id: 'intro',
      label: `${recap.year} Recap`,
      gradient: 'linear-gradient(155deg, #7f1d1d 0%, #be123c 50%, #1e1b4b 100%)',
      render: () => (
        <>
          <div className="story-kicker">
            {options.ownerLabel ? `${options.ownerLabel} · ` : ''}Your Year on YouTube
          </div>
          <h1 className="story-hero-number">{recap.year}</h1>
          <h2 className="story-headline">
            <AnimatedNumber value={recap.total_hours} decimals={1} suffix=" hours" /> of curiosity,
            music, and rabbit holes.
          </h2>
          <p className="story-subtext">
            Across <strong>{recap.total_watches.toLocaleString()}</strong> watch sessions,{' '}
            <strong>{recap.unique_videos.toLocaleString()}</strong> unique videos, and{' '}
            <strong>{recap.unique_channels.toLocaleString()}</strong> creators.
          </p>
        </>
      ),
    },
    {
      id: 'minutes',
      label: 'Minutes Watched',
      gradient: 'linear-gradient(155deg, #4c0519 0%, #9f1239 50%, #111827 100%)',
      render: () => (
        <>
          <div className="story-kicker">Total Screen Time</div>
          <div className="story-hero-number">
            <AnimatedNumber value={Math.round(recap.estimated_minutes)} />
          </div>
          <h2 className="story-headline">minutes watched in {recap.year}</h2>
          <EstimatedBadge percentEstimated={recap.percent_estimated} />
          <p className="story-subtext">
            You tuned in on <strong>{recap.days_active}</strong> distinct days ({recap.timezone}).
            {recap.music_watches > 0 && ` Includes ${recap.music_watches.toLocaleString()} YouTube Music plays.`}
          </p>
        </>
      ),
    },
    {
      id: 'channels',
      label: 'Top Channels',
      gradient: 'linear-gradient(155deg, #78350f 0%, #b45309 50%, #1e1b4b 100%)',
      render: () => (
        <>
          <div className="story-kicker">Creators You Lived With</div>
          <h2 className="story-headline">Your Top 5 Channels</h2>
          {topChannels.length === 0 ? (
            <p className="story-subtext">No channel data available for this year.</p>
          ) : (
            <div className="story-bar-list">
              {topChannels.map((c, idx) => (
                <div key={c.name} className="story-bar-item">
                  <div className="story-bar-top">
                    <span className="story-bar-name">
                      #{idx + 1} {c.name}
                    </span>
                    <span>
                      {Math.round(c.minutes)}m · {c.watches}x
                    </span>
                  </div>
                  <div className="story-bar-track">
                    <div
                      className="story-bar-fill"
                      style={{ width: `${Math.max(8, Math.round((c.minutes / maxChanMin) * 100))}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      ),
    },
    {
      id: 'topics',
      label: 'Top Topics',
      gradient: 'linear-gradient(155deg, #064e3b 0%, #0d9488 52%, #0f172a 100%)',
      render: () => (
        <>
          <div className="story-kicker">Universal Ontology</div>
          <h2 className="story-headline">Top Domains &amp; Leaf Topics</h2>
          {topDomains.length === 0 ? (
            <p className="story-subtext">
              {recap.topics_status_message || 'Topic breakdown is not available for this snapshot.'}
            </p>
          ) : (
            <>
              <DomainDonutSvg domains={topDomains} />
              <div>
                <div className="story-kicker" style={{ marginBottom: '0.4rem' }}>
                  Top Specific Topics
                </div>
                <div className="chip-list">
                  {topLeaves.map((t, idx) => (
                    <span key={t.id} className="chip">
                      #{idx + 1} {t.label} ({Math.round(t.minutes)}m)
                    </span>
                  ))}
                </div>
              </div>
            </>
          )}
        </>
      ),
    },
    {
      id: 'streak',
      label: 'Streak',
      gradient: 'linear-gradient(155deg, #311042 0%, #9333ea 50%, #0f172a 100%)',
      render: () => (
        <>
          <div className="story-kicker">Consistency</div>
          <div className="story-hero-number">
            <AnimatedNumber value={longestStreak.length} suffix=" days" />
          </div>
          <h2 className="story-headline">Your longest daily streak</h2>
          {longestStreak.start && longestStreak.end && (
            <p className="story-subtext">
              From <strong>{longestStreak.start}</strong> to <strong>{longestStreak.end}</strong>
            </p>
          )}
          <div className="story-bar-item" style={{ marginTop: '0.5rem' }}>
            <div className="story-bar-top" style={{ marginBottom: 0 }}>
              <span>Year-end streak</span>
              <span>{currentStreak.length} days</span>
            </div>
          </div>
        </>
      ),
    },
    {
      id: 'busiest',
      label: 'Peak Day & Hour',
      gradient: 'linear-gradient(155deg, #1e3a8a 0%, #2563eb 50%, #0f172a 100%)',
      render: () => (
        <>
          <div className="story-kicker">Prime Time ({recap.timezone})</div>
          <h2 className="story-headline">
            Peak Hour: {formatHourLabel(recap.busiest_hour?.hour ?? 0)}
          </h2>
          {recap.busiest_day && (
            <p className="story-subtext">
              Busiest day: <strong>{recap.busiest_day.date}</strong> with{' '}
              <strong>{Math.round(recap.busiest_day.minutes)} min</strong> across{' '}
              {recap.busiest_day.watches} videos.
            </p>
          )}
          <HourlyHistogramSvg
            buckets={recap.hourly_histogram || []}
            highlightHour={recap.busiest_hour?.hour}
          />
        </>
      ),
    },
    {
      id: 'dayofweek',
      label: 'Day of Week',
      gradient: 'linear-gradient(155deg, #134e4a 0%, #0284c7 55%, #0f172a 100%)',
      render: () => (
        <>
          <div className="story-kicker">Weekly Rhythm</div>
          <h2 className="story-headline">Day of Week Breakdown</h2>
          <DayOfWeekSvg days={recap.day_of_week_distribution || []} />
          <p className="story-subtext">
            Weekdays: <strong>{recap.weekend_vs_weekday?.weekday_pct ?? 0}%</strong> · Weekends:{' '}
            <strong>{recap.weekend_vs_weekday?.weekend_pct ?? 0}%</strong>
          </p>
        </>
      ),
    },
    {
      id: 'monthly',
      label: 'Monthly Pace',
      gradient: 'linear-gradient(155deg, #3730a3 0%, #6d28d9 52%, #0f172a 100%)',
      render: () => {
        const months = recap.monthly_minutes_series || [];
        const peak = [...months].sort((a, b) => b.minutes - a.minutes)[0];
        return (
          <>
            <div className="story-kicker">Season by Season</div>
            <h2 className="story-headline">
              {peak && peak.minutes > 0 ? `${peak.label} topped your year` : 'Your 12-Month Arc'}
            </h2>
            <MonthlySeriesSvg months={months} />
            {peak && peak.minutes > 0 && (
              <p className="story-subtext">
                Peak month: <strong>{peak.label}</strong> with{' '}
                <strong>{Math.round(peak.minutes).toLocaleString()} min</strong> ({peak.watches} plays).
              </p>
            )}
          </>
        );
      },
    },
    {
      id: 'entities',
      label: 'People, Places & Works',
      gradient: 'linear-gradient(155deg, #701a75 0%, #db2777 52%, #0f172a 100%)',
      render: () => {
        const hasAny = people.length > 0 || places.length > 0 || works.length > 0;
        return (
          <>
            <div className="story-kicker">Named Entities</div>
            <h2 className="story-headline">People, Places &amp; Works You Watched</h2>
            {!hasAny ? (
              <p className="story-subtext">
                Entity facets appear when AI topic tagging is enabled for your videos.
              </p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
                {people.length > 0 && (
                  <div>
                    <div className="story-kicker">People &amp; Creators</div>
                    <div className="chip-list">
                      {people.map((p) => (
                        <span key={p.name} className="chip">
                          {p.name}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
                {places.length > 0 && (
                  <div>
                    <div className="story-kicker">Places</div>
                    <div className="chip-list">
                      {places.map((p) => (
                        <span key={p.name} className="chip">
                          {p.name}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
                {works.length > 0 && (
                  <div>
                    <div className="story-kicker">Works &amp; Products</div>
                    <div className="chip-list">
                      {works.map((w) => (
                        <span key={w.name} className="chip">
                          {w.name}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </>
        );
      },
    },
  ];

  // Fun cards (one per card)
  nonPersonalityFunCards.forEach((fc, idx) => {
    slides.push({
      id: `fun-${fc.id}`,
      label: fc.title,
      gradient: FUN_GRADIENTS[idx % FUN_GRADIENTS.length],
      render: () => (
        <>
          <div className="story-kicker">Spotlight Badge</div>
          <h2 className="story-headline">{fc.title}</h2>
          <div className="story-hero-number" style={{ fontSize: 'clamp(1.85rem, 6.5vw, 2.55rem)' }}>
            {fc.value}
          </div>
          <p className="story-subtext">{fc.blurb}</p>
        </>
      ),
    });
  });

  // Personality summary card
  slides.push({
    id: 'personality',
    label: 'Viewer Personality',
    gradient: 'linear-gradient(155deg, #831843 0%, #7e22ce 50%, #0f172a 100%)',
    render: () => (
      <>
        <div className="story-kicker">Your {recap.year} Archetype</div>
        <h2 className="story-hero-number" style={{ fontSize: 'clamp(1.9rem, 7vw, 2.75rem)' }}>
          {recap.archetype || personalityCard?.value || 'The Curious Viewer'}
        </h2>
        <p className="story-subtext">
          {personalityCard?.blurb ||
            'Your watch history blends deep dives, trusted creators, and unexpected discoveries.'}
        </p>
      </>
    ),
  });

  // Final summary card with Share and Download buttons
  slides.push({
    id: 'final-summary',
    label: 'Summary',
    gradient: 'linear-gradient(155deg, #1a0b2e 0%, #9f1239 48%, #0f172a 100%)',
    render: () => (
      <>
        <div className="story-kicker">{recap.year} Wrapped Summary</div>
        <h2 className="story-headline">
          {Math.round(recap.estimated_minutes).toLocaleString()} min · {recap.total_hours} hrs
        </h2>
        <div className="story-bar-list">
          <div className="story-bar-item">
            <div className="story-bar-top" style={{ marginBottom: 0 }}>
              <span>#1 Channel</span>
              <span>{topChannels[0]?.name || '—'}</span>
            </div>
          </div>
          <div className="story-bar-item">
            <div className="story-bar-top" style={{ marginBottom: 0 }}>
              <span>#1 Domain</span>
              <span>{topDomains[0]?.label || '—'}</span>
            </div>
          </div>
          <div className="story-bar-item">
            <div className="story-bar-top" style={{ marginBottom: 0 }}>
              <span>Archetype</span>
              <span>{recap.archetype}</span>
            </div>
          </div>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', marginTop: '0.4rem' }}>
          <DownloadPosterButton
            recap={recap}
            ownerLabel={options.ownerLabel}
            buttonLabel="Download Image"
          />
          {!options.isPublic && options.onOpenShare && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={(e) => {
                e.stopPropagation();
                options.onOpenShare?.();
              }}
            >
              Share Link
            </button>
          )}
          {!options.isPublic && options.onOpenDashboard && (
            <button
              type="button"
              className="btn btn-secondary"
              onClick={(e) => {
                e.stopPropagation();
                options.onOpenDashboard?.();
              }}
            >
              Full Dashboard
            </button>
          )}
        </div>
        {options.isPublic && (
          <p className="story-subtext" style={{ fontSize: '0.78rem', marginTop: '0.5rem' }}>
            made with YouTube Wrapped beta · Not affiliated with YouTube or Google
          </p>
        )}
      </>
    ),
  });

  return slides;
}
