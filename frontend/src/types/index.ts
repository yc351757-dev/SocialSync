export type Platform = "facebook" | "instagram" | "youtube";

export type WorkspaceRole = "owner" | "admin" | "editor" | "viewer";

export interface User {
  id: string;
  email: string;
  full_name: string;
  is_verified: boolean;
  timezone: string;
  avatar_url?: string | null;
  created_at: string;
}

export interface Workspace {
  id: string;
  name: string;
  slug: string;
  owner_id: string;
  plan: string;
  role: WorkspaceRole;
  created_at: string;
}

export interface WorkspaceMember {
  id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: WorkspaceRole;
  created_at: string;
}

export interface SocialAccount {
  id: string;
  workspace_id: string;
  platform: Platform;
  platform_account_id: string;
  account_name: string;
  username?: string | null;
  profile_picture_url?: string | null;
  status: "connected" | "expired" | "revoked" | "error";
  scopes?: string[];
  token_expires_at?: string | null;
  last_synced_at?: string | null;
  metadata?: Record<string, unknown> | null;
  is_mock?: boolean;
  created_at: string;
}

export interface IntegrationConfigStatus {
  facebook: { configured: boolean; missing: string[] };
  instagram: { configured: boolean; missing: string[] };
  youtube: { configured: boolean; missing: string[] };
  dev_mock_mode: boolean;
  storage_provider: string;
}

export interface MediaItem {
  id: string;
  workspace_id: string;
  filename: string;
  original_filename: string;
  mime_type: string;
  media_type: "image" | "video";
  file_size_bytes: number;
  width?: number | null;
  height?: number | null;
  duration_seconds?: number | null;
  storage_provider: "local" | "cloudinary" | "s3";
  url: string;
  thumbnail_url?: string | null;
  created_at: string;
}

export interface PostTarget {
  id: string;
  post_id: string;
  social_account_id: string;
  platform: Platform;
  account_name?: string;
  custom_caption?: string | null;
  custom_title?: string | null;
  custom_description?: string | null;
  platform_config?: Record<string, unknown> | null;
  status: "pending" | "queued" | "publishing" | "published" | "failed" | "cancelled";
  platform_post_id?: string | null;
  platform_post_url?: string | null;
  error_message?: string | null;
  published_at?: string | null;
}

export interface Post {
  id: string;
  workspace_id: string;
  created_by: string;
  title?: string | null;
  base_caption?: string | null;
  hashtags: string[];
  status:
    | "draft"
    | "scheduled"
    | "publishing"
    | "published"
    | "partially_published"
    | "failed"
    | "cancelled";
  scheduled_at?: string | null;
  timezone: string;
  published_at?: string | null;
  media_items: MediaItem[];
  targets: PostTarget[];
  created_at: string;
  updated_at: string;
}

export interface PublishingJob {
  id: string;
  post_id: string;
  post_target_id: string;
  status: "pending" | "running" | "retrying" | "succeeded" | "failed" | "cancelled";
  attempt_count: number;
  max_attempts: number;
  scheduled_for?: string | null;
  next_retry_at?: string | null;
  last_error?: string | null;
  started_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface PublishingLog {
  id: string;
  job_id?: string | null;
  post_id: string;
  post_target_id?: string | null;
  level: "info" | "warning" | "error";
  event: string;
  message: string;
  details?: Record<string, unknown> | null;
  created_at: string;
}

export interface AnalyticsOverview {
  total_views: number | null;
  total_likes: number | null;
  total_comments: number | null;
  total_shares: number | null;
  total_followers: number | null;
  total_reach: number | null;
  total_impressions: number | null;
  engagement_rate: number | null;
  has_data: boolean;
  unavailable_metrics: string[];
  platform_breakdown: Array<{
    platform: Platform;
    views: number | null;
    likes: number | null;
    comments: number | null;
    shares: number | null;
    followers: number | null;
    reach: number | null;
    impressions: number | null;
    engagement_rate: number | null;
    is_mock?: boolean;
  }>;
  timeseries: Array<{
    date: string;
    views: number;
    engagement: number;
    reach: number;
  }>;
  top_posts: Array<{
    post_id: string;
    title: string;
    platform: Platform;
    published_at: string;
    views: number | null;
    likes: number | null;
    comments: number | null;
    platform_post_url?: string | null;
  }>;
}

export interface NotificationItem {
  id: string;
  type: string;
  title: string;
  message: string;
  link?: string | null;
  is_read: boolean;
  created_at: string;
}

export interface DashboardSummary {
  connected_accounts_count: number;
  published_posts_count: number;
  scheduled_posts_count: number;
  total_views: number | null;
  total_engagement: number | null;
  accounts: SocialAccount[];
  recent_activity: Post[];
  upcoming_scheduled: Post[];
  performance_series: Array<{
    date: string;
    views: number;
    engagement: number;
  }>;
}

export interface TargetValidationIssue {
  social_account_id: string;
  platform: Platform;
  valid: boolean;
  errors: string[];
  warnings: string[];
}

