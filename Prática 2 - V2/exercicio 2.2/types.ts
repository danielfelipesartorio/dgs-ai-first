export interface QueryRequest {
  question: string;
  attendantId?: string;
}

export interface SourceDocument {
  documentId: string;
  title: string;
}

export interface QueryResponse {
  answer: string;
  sourceDocuments: SourceDocument[];
  latencyMs: number;
}

export interface ChunkResult {
  content: string;
  documentId: string;
  score: number;
  vigencia?: string;
}
