import {
  ApiError,
  apiRequest,
  buildApiUrl,
  parseErrorMessage,
} from "./apiClient";
import type { ChatResponse, OrderPreviewResponse } from "../types/api";

export interface StreamHandlers {
  onMeta?: (conversationId: string) => void;
  onToolStart?: (tool: string) => void;
  onToolEnd?: (tool: string) => void;
  onToken?: (text: string) => void;
  onDone?: (payload: {
    conversation_id: string;
    reply: string;
    pending_confirmation: OrderPreviewResponse | null;
  }) => void;
}

export const chatService = {
  sendMessage(
    token: string,
    message: string,
    conversation_id?: string | null
  ): Promise<ChatResponse> {
    return apiRequest<ChatResponse>("/api/chat", {
      method: "POST",
      token,
      body: {
        message,
        conversation_id: conversation_id ?? null,
      },
    });
  },

  async streamMessage(
    token: string,
    message: string,
    conversation_id: string | null,
    handlers: StreamHandlers,
    signal?: AbortSignal
  ): Promise<void> {
    const response = await fetch(buildApiUrl("/api/chat/stream"), {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        message,
        conversation_id: conversation_id ?? null,
      }),
      signal,
    });

    if (!response.ok) {
      const msg = await parseErrorMessage(response);
      throw new ApiError(response.status, msg);
    }

    if (!response.body) {
      throw new ApiError(500, "Streaming response body unavailable.");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";

      for (const frame of frames) {
        let eventName = "message";
        let dataLine = "";
        for (const line of frame.split("\n")) {
          if (line.startsWith("event:")) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            dataLine += line.slice(5).trim();
          }
        }
        if (!dataLine) continue;
        const payload = JSON.parse(dataLine);

        if (eventName === "meta" && payload.conversation_id) {
          handlers.onMeta?.(payload.conversation_id);
        } else if (eventName === "tool_start" && payload.tool) {
          handlers.onToolStart?.(payload.tool);
        } else if (eventName === "tool_end" && payload.tool) {
          handlers.onToolEnd?.(payload.tool);
        } else if (eventName === "token" && payload.text) {
          handlers.onToken?.(payload.text);
        } else if (eventName === "done") {
          handlers.onDone?.(payload);
        } else if (eventName === "error") {
          throw new ApiError(
            payload.status_code ?? 500,
            payload.detail ?? "Assistant error."
          );
        }
      }
    }
  },
};
