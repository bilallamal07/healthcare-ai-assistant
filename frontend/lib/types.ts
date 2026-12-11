export type Gender = "male" | "female" | "other" | "unspecified";

export interface Case {
  id: string;
  title: string;
  age: number | null;
  gender: Gender;
  brief_history: string | null;
  created_at: string;
  updated_at: string;
}

export interface CaseCreate {
  title: string;
  age?: number | null;
  gender?: Gender;
  brief_history?: string | null;
}

export type CaseUpdate = Partial<CaseCreate>;

export const GENDERS: Gender[] = ["male", "female", "other", "unspecified"];

export interface DocumentMeta {
  id: string;
  case_id: string;
  filename: string;
  content_type: string | null;
  size_bytes: number;
  category: "document" | "image";
  has_text: boolean;
  created_at: string;
}

export type Confidence = "high" | "medium" | "low";

export interface Finding {
  id: string;
  case_id: string;
  document_id: string | null;
  title: string;
  detail: string | null;
  confidence: Confidence;
  is_critical: boolean;
  created_at: string;
}

export interface AnalysisResult {
  document_id: string;
  summary: string;
  findings: Finding[];
}

export interface ChatMessage {
  id: string;
  case_id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export interface Report {
  case_id: string;
  content: string;
  updated_at: string;
}

export interface Exercise {
  id: string;
  name: string;
  body_part: string;
  target: string;
  secondary_muscles: string[];
  equipment: string;
  steps: string[];
  gender: string; // "unisex" for today's catalog; ready for gender-specific variants
  image_url: string; // backend-relative, e.g. /exercise-media/images/0001-x.jpg
  gif_url: string | null; // null when the source has no animation (image-only)
}

export interface ExercisePlan {
  case_id: string;
  suitable: boolean; // false = model judged exercise not advisable right now
  summary: string;
  target_areas: string[];
  avoid_areas: string[];
  count: number;
  sets: number;
  reps: string;
  frequency_per_week: number;
  precautions: string[];
  notes: string;
  exercises: Exercise[];
  updated_at: string;
}
