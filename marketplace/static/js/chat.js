(() => {
  "use strict";

  const form = document.querySelector("[data-chat-form]");
  const list = document.querySelector("[data-chat-messages]");
  const scope = document.querySelector("[data-chat-scope]");
  const recipient = document.querySelector("[data-chat-recipient]");
  const historyButton = document.querySelector("[data-chat-history]");
  const status = document.querySelector("[data-chat-status]");
  if (
    !form ||
    !list ||
    !(scope instanceof HTMLSelectElement) ||
    !(recipient instanceof HTMLSelectElement) ||
    !(historyButton instanceof HTMLButtonElement) ||
    !status ||
    typeof window.io !== "function"
  ) {
    return;
  }

  const socket = window.io();
  const appendMessage = (message) => {
    const item = document.createElement("li");
    const sender = document.createElement("strong");
    const body = document.createElement("span");
    sender.textContent = `${message.sender_id}: `;
    body.textContent = message.body;
    item.append(sender, body);
    list.append(item);
  };

  const historyUrl = () => {
    if (scope.value === "global") {
      return "/chat/history/global";
    }
    if (!recipient.value) {
      return null;
    }
    return `/chat/history/direct/${encodeURIComponent(recipient.value)}`;
  };

  const loadHistory = async () => {
    const url = historyUrl();
    if (!url) {
      status.textContent = "대화 상대를 선택하세요.";
      return;
    }
    const response = await fetch(url, {
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    });
    if (!response.ok) {
      status.textContent = "채팅 기록을 불러오지 못했습니다.";
      return;
    }
    const payload = await response.json();
    list.replaceChildren();
    for (const message of payload.messages) {
      appendMessage(message);
    }
    status.textContent = "채팅 기록을 불러왔습니다.";
  };

  socket.on("chat_message", appendMessage);
  socket.on("connect", loadHistory);

  scope.addEventListener("change", () => {
    recipient.disabled = scope.value !== "direct";
    list.replaceChildren();
    status.textContent = "";
  });
  recipient.addEventListener("change", loadHistory);
  historyButton.addEventListener("click", loadHistory);

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const input = form.elements.namedItem("body");
    if (!(input instanceof HTMLInputElement)) {
      return;
    }
    const eventName = scope.value === "direct" ? "send_direct" : "send_global";
    const payload =
      eventName === "send_direct"
        ? { body: input.value, recipient_id: recipient.value }
        : { body: input.value };
    socket.emit(eventName, payload, (ack) => {
      if (ack.ok) {
        input.value = "";
        status.textContent = "";
      } else {
        status.textContent = "메시지를 보낼 수 없습니다.";
      }
    });
  });
})();
