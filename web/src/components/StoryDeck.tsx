import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import type { RecapData } from '../api';
import { buildStorySlides } from './storyCards';

export const StoryDeck: React.FC<{
  recap: RecapData;
  isPublic?: boolean;
  ownerLabel?: string;
  onOpenShare?: () => void;
  onOpenDashboard?: () => void;
}> = ({ recap, isPublic = false, ownerLabel, onOpenShare, onOpenDashboard }) => {
  const prefersReducedMotion = useReducedMotion();
  const slides = useMemo(
    () =>
      buildStorySlides(recap, {
        isPublic,
        ownerLabel,
        onOpenShare,
        onOpenDashboard,
      }),
    [recap, isPublic, ownerLabel, onOpenShare, onOpenDashboard],
  );

  const [index, setIndex] = useState(0);
  const [direction, setDirection] = useState<1 | -1>(1);
  const touchStartX = useRef<number | null>(null);

  useEffect(() => {
    setIndex(0);
  }, [recap.year]);

  const goNext = useCallback(() => {
    setDirection(1);
    setIndex((prev) => (prev < slides.length - 1 ? prev + 1 : prev));
  }, [slides.length]);

  const goPrev = useCallback(() => {
    setDirection(-1);
    setIndex((prev) => (prev > 0 ? prev - 1 : prev));
  }, []);

  const goTo = useCallback(
    (target: number) => {
      if (target < 0 || target >= slides.length) return;
      setDirection(target >= index ? 1 : -1);
      setIndex(target);
    },
    [index, slides.length],
  );

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'ArrowRight' || e.key === ' ') {
        e.preventDefault();
        goNext();
      } else if (e.key === 'ArrowLeft') {
        e.preventDefault();
        goPrev();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [goNext, goPrev]);

  const activeSlide = slides[index] || slides[0];

  const handleFrameClick = (e: React.MouseEvent<HTMLDivElement>) => {
    const targetEl = e.target as HTMLElement;
    if (targetEl.closest('button, a, input, select')) {
      return;
    }
    const rect = e.currentTarget.getBoundingClientRect();
    const clickX = e.clientX - rect.left;
    if (clickX < rect.width * 0.34) {
      goPrev();
    } else {
      goNext();
    }
  };

  const handleTouchStart = (e: React.TouchEvent<HTMLDivElement>) => {
    if (e.touches.length === 1) {
      touchStartX.current = e.touches[0].clientX;
    }
  };

  const handleTouchEnd = (e: React.TouchEvent<HTMLDivElement>) => {
    if (touchStartX.current === null || e.changedTouches.length === 0) return;
    const dx = e.changedTouches[0].clientX - touchStartX.current;
    touchStartX.current = null;
    if (Math.abs(dx) > 42) {
      if (dx < 0) {
        goNext();
      } else {
        goPrev();
      }
    }
  };

  return (
    <div className="story-stage">
      <div
        className="story-phone-frame"
        style={{ background: activeSlide.gradient }}
        onClick={handleFrameClick}
        onTouchStart={handleTouchStart}
        onTouchEnd={handleTouchEnd}
        role="region"
        aria-roledescription="story carousel"
        aria-label={`Recap story card ${index + 1} of ${slides.length}: ${activeSlide.label}`}
      >
        {/* Top story progress bars */}
        <div>
          <div className="story-progress-bars" role="tablist" aria-label="Story progress">
            {slides.map((s, idx) => {
              const fillPct = idx < index ? 100 : idx === index ? 100 : 0;
              return (
                <button
                  key={s.id}
                  type="button"
                  role="tab"
                  aria-selected={idx === index}
                  aria-label={`Jump to card ${idx + 1}: ${s.label}`}
                  className="story-progress-segment"
                  onClick={(e) => {
                    e.stopPropagation();
                    goTo(idx);
                  }}
                >
                  <div className="story-progress-fill" style={{ width: `${fillPct}%` }} />
                </button>
              );
            })}
          </div>

          <div className="story-header-row">
            <span>
              ▶ YouTube Wrapped <span style={{ opacity: 0.75 }}>beta</span>
            </span>
            <span>
              {index + 1} / {slides.length}
            </span>
          </div>
        </div>

        {/* Animated Slide Content */}
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={activeSlide.id}
            className="story-body"
            initial={
              prefersReducedMotion
                ? { opacity: 1 }
                : { opacity: 0, x: direction * 36 }
            }
            animate={{ opacity: 1, x: 0 }}
            exit={
              prefersReducedMotion
                ? { opacity: 1 }
                : { opacity: 0, x: direction * -36 }
            }
            transition={{ duration: prefersReducedMotion ? 0 : 0.24, ease: 'easeOut' }}
          >
            {activeSlide.render()}
          </motion.div>
        </AnimatePresence>

        {/* Bottom navigation controls */}
        <div className="story-footer-controls">
          <button
            type="button"
            className="story-nav-btn"
            onClick={(e) => {
              e.stopPropagation();
              goPrev();
            }}
            disabled={index === 0}
            aria-label="Previous story card"
          >
            ← Prev
          </button>
          <span style={{ fontSize: '0.75rem', color: 'rgba(255,255,255,0.8)', fontWeight: 600 }}>
            Swipe, tap, or use ← →
          </span>
          <button
            type="button"
            className="story-nav-btn"
            onClick={(e) => {
              e.stopPropagation();
              goNext();
            }}
            disabled={index === slides.length - 1}
            aria-label="Next story card"
          >
            Next →
          </button>
        </div>
      </div>
    </div>
  );
};
