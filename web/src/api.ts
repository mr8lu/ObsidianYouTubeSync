export interface User {
  id: number;
  email: string;
  display_name: string | null;
  timezone: string;
  share_display_name: boolean;
  share_display_name_opt_in: boolean;
  is_admin: boolean;
  created_at: string;
}

export interface UploadStats {
  total_entries?: number;
  kept?: number;
  skipped_ads?: number;
  skipped_non_youtube?: number;
  skipped_no_video_id?: number;
  skipped_missing_timestamp?: number;
  deduplicated?: number;
  music_count?: number;
  shorts_count?: number;
  inserted?: number;
  first_watch?: string | null;
  last_watch?: string | null;
}

export interface UploadRecord {
  id: number;
  user_id: number;
  filename: string;
  uploaded_at: string;
  status: string;
  stats: UploadStats;
  error: string | null;
}

export interface UploadResponse {
  upload_id: number;
  job_id: number;
  filename: string;
  status: string;
  stats: UploadStats;
}

export interface JobRecord {
  id: number;
  user_id: number;
  kind: string;
  status: 'queued' | 'running' | 'ready' | 'partial' | 'error' | string;
  progress: number;
  total: number;
  message: string | null;
  created_at: string;
  updated_at: string;
}

export interface RecapTotals {
  watches: number;
  unique_videos: number;
  unique_channels: number;
  estimated_minutes: number;
  estimated_hours: number;
  days_active: number;
  percent_estimated: number;
  watch_time_is_estimated: boolean;
}

export interface ChannelItem {
  name: string;
  minutes: number;
  watches: number;
  count: number;
  share_pct: number;
}

export interface TopicItem {
  id: string;
  topic: string;
  label: string;
  minutes: number;
  watches: number;
  count: number;
}

export interface EntityItem {
  name: string;
  minutes: number;
  watches: number;
  count: number;
}

export interface TopEntities {
  people: EntityItem[];
  places: EntityItem[];
  works: EntityItem[];
  organizations?: EntityItem[];
  all?: EntityItem[];
}

export interface FormatItem {
  format: string;
  minutes: number;
  watches: number;
  count: number;
}

export interface StreakSpan {
  length: number;
  start: string | null;
  end: string | null;
}

export interface BusiestDay {
  date: string;
  minutes: number;
  watches: number;
}

export interface BusiestHour {
  hour: number;
  watches: number;
  minutes: number;
}

export interface DayOfWeekItem {
  day: string;
  weekday_index?: number;
  watches: number;
  minutes: number;
}

export interface HourlyBucket {
  hour: number;
  watches: number;
  minutes: number;
}

export interface MonthlyItem {
  month: number;
  label: string;
  minutes: number;
  watches: number;
}

export interface VideoSpotlight {
  video_id: string;
  title: string;
  channel_name: string | null;
  watches: number;
  minutes: number;
}

export interface FirstVideo {
  video_id: string;
  title: string;
  channel_name: string | null;
  watched_at: string;
}

export interface FunCard {
  id: string;
  title: string;
  value: string;
  blurb: string;
}

export interface RecapData {
  year: number;
  timezone: string;
  topics_available: boolean;
  topics_status_message?: string;
  topic_coverage_pct: number;
  totals: RecapTotals;
  total_watches: number;
  unique_videos: number;
  unique_channels: number;
  estimated_minutes: number;
  total_hours: number;
  days_active: number;
  percent_estimated: number;
  music_watches: number;
  short_watches: number;
  shorts_count: number;
  top_channels: ChannelItem[];
  top_channels_by_minutes: ChannelItem[];
  top_channels_by_watches: ChannelItem[];
  top_domains: TopicItem[];
  top_categories: TopicItem[];
  top_topics: TopicItem[];
  top_entities: TopEntities;
  top_formats: FormatItem[];
  streaks: {
    longest_streak: StreakSpan;
    current_streak: StreakSpan;
  };
  longest_streak: StreakSpan;
  current_streak: StreakSpan;
  busiest_day: BusiestDay | null;
  busiest_hour: BusiestHour;
  day_of_week_distribution: DayOfWeekItem[];
  hourly_histogram: HourlyBucket[];
  monthly_minutes_series: MonthlyItem[];
  most_rewatched_video?: VideoSpotlight | null;
  first_video_of_year?: FirstVideo | null;
  late_night_share_pct: number;
  weekend_vs_weekday: {
    weekend_pct: number;
    weekday_pct: number;
    weekend_minutes: number;
    weekday_minutes: number;
  };
  music_vs_video: {
    music_pct: number;
    video_pct: number;
    music_minutes: number;
    video_minutes: number;
  };
  fun_cards: FunCard[];
  archetype: string;
  available_years?: number[];
}

export interface ShareLinkCreated {
  id: number;
  token: string;
  url_path: string;
  recap_id: number;
  year: number;
  created_at: string;
  revoked_at: string | null;
}

export interface ShareLinkRecord {
  id: number;
  token_hash: string;
  recap_id: number;
  year: number;
  created_at: string;
  revoked_at: string | null;
}

export interface PublicShareResponse {
  display_name: string;
  year: number;
  shared_at: string;
  recap: RecapData;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

type UnauthorizedHandler = () => void;
let onUnauthorizedCallback: UnauthorizedHandler | null = null;

export function setUnauthorizedHandler(fn: UnauthorizedHandler | null): void {
  onUnauthorizedCallback = fn;
}

async function requestJson<T>(
  path: string,
  options: RequestInit = {},
  triggerAuthRedirect = true,
): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (!(options.body instanceof FormData) && !headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(path, {
    ...options,
    headers,
    credentials: 'same-origin',
  });

  if (res.status === 401) {
    if (triggerAuthRedirect && onUnauthorizedCallback) {
      onUnauthorizedCallback();
    }
    let detail = 'Please sign in to continue.';
    try {
      const errJson = (await res.json()) as { detail?: string };
      if (errJson.detail) detail = errJson.detail;
    } catch {
      // ignore parse errors
    }
    throw new ApiError(detail, 401);
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errJson = (await res.json()) as { detail?: string };
      if (typeof errJson.detail === 'string') {
        detail = errJson.detail;
      }
    } catch {
      // ignore parse errors
    }
    throw new ApiError(detail, res.status);
  }

  return (await res.json()) as T;
}

export const api = {
  getMe(silent = false): Promise<{ user: User }> {
    return requestJson<{ user: User }>('/api/me', { method: 'GET' }, !silent);
  },

  login(email: string, password: string): Promise<{ user: User }> {
    return requestJson<{ user: User }>(
      '/api/auth/login',
      {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      },
      false,
    );
  },

  signup(payload: {
    invite_code: string;
    email: string;
    password: string;
    display_name?: string;
    share_display_name?: boolean;
    timezone?: string;
  }): Promise<{ user: User }> {
    return requestJson<{ user: User }>(
      '/api/auth/signup',
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
      false,
    );
  },

  logout(): Promise<{ ok: boolean }> {
    return requestJson<{ ok: boolean }>('/api/auth/logout', { method: 'POST' }, false);
  },

  updateMe(payload: {
    display_name?: string;
    timezone?: string;
    share_display_name_opt_in?: boolean;
  }): Promise<{ user: User }> {
    return requestJson<{ user: User }>('/api/me', {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  deleteMyData(): Promise<{ ok: boolean; deleted: Record<string, number> }> {
    return requestJson<{ ok: boolean; deleted: Record<string, number> }>('/api/me/data', {
      method: 'DELETE',
    });
  },

  deleteAccount(): Promise<{ ok: boolean }> {
    return requestJson<{ ok: boolean }>('/api/me', {
      method: 'DELETE',
    });
  },

  uploadTakeout(file: File): Promise<UploadResponse> {
    const form = new FormData();
    form.append('file', file);
    return requestJson<UploadResponse>('/api/uploads', {
      method: 'POST',
      body: form,
    });
  },

  listUploads(): Promise<{ uploads: UploadRecord[] }> {
    return requestJson<{ uploads: UploadRecord[] }>('/api/uploads');
  },

  getJob(jobId: number): Promise<{ job: JobRecord }> {
    return requestJson<{ job: JobRecord }>(`/api/jobs/${jobId}`);
  },

  getRecap(year?: number, refresh = false): Promise<RecapData> {
    const params = new URLSearchParams();
    if (year !== undefined) params.set('year', String(year));
    if (refresh) params.set('refresh', 'true');
    const qs = params.toString();
    return requestJson<RecapData>(`/api/recap${qs ? `?${qs}` : ''}`);
  },

  createShare(year?: number): Promise<ShareLinkCreated> {
    return requestJson<ShareLinkCreated>('/api/share', {
      method: 'POST',
      body: JSON.stringify({ year: year ?? null }),
    });
  },

  listShares(): Promise<{ shares: ShareLinkRecord[] }> {
    return requestJson<{ shares: ShareLinkRecord[] }>('/api/share');
  },

  revokeShare(shareId: number | string): Promise<{ ok: boolean }> {
    return requestJson<{ ok: boolean }>(`/api/share/${encodeURIComponent(String(shareId))}`, {
      method: 'DELETE',
    });
  },

  getPublicShare(token: string): Promise<PublicShareResponse> {
    return requestJson<PublicShareResponse>(
      `/api/public/share/${encodeURIComponent(token)}`,
      { method: 'GET' },
      false,
    );
  },
};
