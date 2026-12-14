
const chatContainer = document.getElementById("chatContainer");
const userInput = document.getElementById("userInput");
const sendButton = document.getElementById("sendButton");


function addMessage(message, sender) {

    const messageDiv = document.createElement("div");
    messageDiv.className = `message ${sender}-message`;

    const avatar = document.createElement("div");
    avatar.className = "avatar";
    avatar.textContent = sender === "bot" ? "✚" : "U";

    const content = document.createElement("div");
    content.className = "message-content";

    // Use textContent to prevent HTML injection.
    content.textContent = message;

    messageDiv.appendChild(avatar);
    messageDiv.appendChild(content);

    chatContainer.appendChild(messageDiv);

    chatContainer.scrollTop = chatContainer.scrollHeight;

}


async function sendMessage() {

    const message = userInput.value.trim();

    if (message === "") {
        return;
    }

    if (message.length > 500) {
        addMessage("Please keep your question under 500 characters.", "bot");
        return;
    }

    addMessage(message, "user");

    userInput.value = "";
    sendButton.disabled = true;

    const loadingMessage = "Please wait, searching medical knowledge base...";

    addMessage(loadingMessage, "bot");

    const loadingElement = chatContainer.lastElementChild;

    try {

        const response = await fetch("/chat", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                message: message
            })

        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.response || "Unable to process your question.");
        }

        loadingElement.querySelector(".message-content").textContent =
            data.response;

    } catch (error) {

        loadingElement.querySelector(".message-content").textContent =
            "Unable to connect to the server. Please try again.";

    } finally {

        sendButton.disabled = false;
        userInput.focus();

        chatContainer.scrollTop = chatContainer.scrollHeight;

    }

}


function sendSuggestion(question) {

    userInput.value = question;
    sendMessage();

}


userInput.addEventListener("keypress", function(event) {

    if (event.key === "Enter") {
        sendMessage();
    }

});
