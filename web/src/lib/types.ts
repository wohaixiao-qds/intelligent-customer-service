export type CitationItem = {
  document_id: string;
  chunk_id: string;
  title: string;
  category: string;
  match_reason?: string[];
};

export type TraceSummary = {
  intent: string;
  retrieval_confidence: number;
  confidence_level: "high" | "medium" | "low";
  hit_count: number;
  has_conflict?: boolean;
  risk_level: string;
};

export type ChatResponse = {
  session_id: string | null;
  response_log_id: string | null;
  answer: string;
  confidence: number;
  action: "reply" | "clarify" | "handoff";
  citations: CitationItem[];
  trace_summary: TraceSummary;
  handoff_ticket?: {
    ticket_id: string;
    status: string;
    priority: string;
  } | null;
  created_at: string;
};

export type AuthTokenResponse = {
  access_token: string;
  token_type: string;
  expires_at: string;
  tenant: {
    id: string;
    name: string;
    slug: string;
    status: string;
  };
  user: {
    id: string;
    email: string;
    full_name: string;
    status: string;
    role: string;
  };
};

export type AuthMeResponse = {
  tenant: {
    id: string;
    name: string;
    slug: string;
    status: string;
  };
  user: {
    id: string;
    email: string;
    full_name: string;
    status: string;
    role: string;
  };
};

export type ChatMessage = {
  id: string;
  role: string;
  content: string;
  created_at: string;
};

export type ChatSessionDetail = {
  session_id: string;
  status: string;
  channel: string;
  user_id: string | null;
  messages: ChatMessage[];
};

export type ChatSessionSummary = {
  session_id: string;
  status: string;
  channel: string;
  user_id: string | null;
  summary: string | null;
  message_count: number;
  created_at: string;
  updated_at: string;
};

export type ChatSessionListResponse = {
  items: ChatSessionSummary[];
};

export type KnowledgeItem = {
  id: string;
  title: string;
  category: string;
  status: string;
  priority: number;
  extra_metadata: Record<string, unknown>;
  updated_at: string;
};

export type KnowledgeListResponse = {
  items: KnowledgeItem[];
  total: number;
  page: number;
  page_size: number;
};

export type KnowledgeVersion = {
  id: string;
  version: string;
  content: string;
  change_summary: string | null;
  is_active: boolean;
  published_at: string | null;
  created_at: string;
  updated_at: string;
};

export type KnowledgeDetail = {
  id: string;
  title: string;
  category: string;
  tags: string[];
  source: string;
  source_ref: string | null;
  status: string;
  priority: number;
  effective_from: string | null;
  effective_to: string | null;
  owner: string | null;
  current_version_id: string | null;
  extra_metadata: Record<string, unknown>;
  versions: KnowledgeVersion[];
  updated_at: string;
};

export type KnowledgeMutationResponse = {
  id: string;
  status: string;
  version?: string;
  current_version_id?: string;
};

export type TraceRetrievalHit = {
  chunk_id: string;
  title: string;
  category?: string | null;
  score: number;
  source_type: string | null;
  match_reason?: string[];
  score_breakdown?: Record<string, unknown>;
};

export type TraceNode = {
  node_name: string;
  status: string;
  duration_ms: number | null;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  created_at: string;
};

export type TraceDetail = {
  session_id: string;
  response_log_id: string | null;
  query: string | null;
  intent: string | null;
  tool_calls: {
    tool_name: string;
    result_status: string | null;
    error_code: string | null;
  }[];
  retrieval: {
    confidence: number;
    confidence_level?: "high" | "medium" | "low";
    normalized_query?: string | null;
    filters?: Record<string, unknown>;
    recall_summary?: Record<string, unknown>;
    rerank_summary?: Record<string, unknown>;
    retrieval_reason?: string | null;
    hit_count?: number;
    has_conflict?: boolean;
    final_action?: string | null;
    hits: TraceRetrievalHit[];
  };
  response: {
    confidence: number;
    confidence_level?: "high" | "medium" | "low";
    action: string | null;
    risk_level: string | null;
    risk_tags: string[];
    draft_answer: string | null;
    final_answer: string | null;
    suggested_next_action: string | null;
    scenario?: string | null;
    decision_reason?: string | null;
    evidence_status?: string | null;
    handoff_reason?: string | null;
  };
  nodes: TraceNode[];
};

export type FeedbackCreateResponse = {
  id: string;
};

export type TicketSummary = {
  id: string;
  session_id: string;
  subject: string;
  status: string;
  priority: string;
  queue_name: string;
  assigned_user_id: string | null;
  handoff_reason: string | null;
  latest_customer_message: string | null;
  updated_at: string;
};

export type TicketActivity = {
  id: string;
  actor_user_id: string | null;
  activity_type: string;
  note: string | null;
  details: Record<string, unknown>;
  created_at: string;
};

export type TicketDetail = TicketSummary & {
  summary: string | null;
  source: string;
  extra_metadata: Record<string, unknown>;
  created_at: string;
  activities: TicketActivity[];
};

export type TicketListResponse = {
  items: TicketSummary[];
};
