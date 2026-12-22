const productsList = document.getElementById("products-list");
const refreshButton = document.getElementById("refresh-button");

const loginForm = document.getElementById("login-form");
const authStatus = document.getElementById("auth-status");
const logoutButton = document.getElementById("logout-button");

let accessToken = null;

function showAuthStatus(message, isError = false) {
    authStatus.textContent = message;
    authStatus.className = isError ? "error-message" : "";
}

async function login(event) {
    event.preventDefault();

    const username = document.getElementById("username").value;
    const password = document.getElementById("password").value;

    try {
        const response = await fetch("/auth/login", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ username, password })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || `Ошибка входа: ${response.status}`);
        }

        accessToken = data.access_token;

        const userResponse = await fetch("/auth/me", {
            headers: {
                "Authorization": `Bearer ${accessToken}`
            }
        });

        const user = await userResponse.json();

        if (!userResponse.ok) {
            throw new Error(user.detail || "Не удалось получить данные пользователя");
        }

        showAuthStatus(
            `Вы вошли как ${user.username} (${user.role}).`
        );

        loginForm.hidden = true;
        logoutButton.hidden = false;
    } catch (error) {
        accessToken = null;
        showAuthStatus(error.message, true);
    }
}

function logout() {
    accessToken = null;

    loginForm.reset();
    loginForm.hidden = false;
    logoutButton.hidden = true;

    showAuthStatus("Вы не авторизованы.");
}

async function loadProducts() {
    productsList.replaceChildren();

    const loading = document.createElement("p");
    loading.textContent = "Загрузка товаров...";
    productsList.append(loading);

    try {
        const response = await fetch("/api/products?limit=100");

        if (!response.ok) {
            throw new Error(`Ошибка загрузки: ${response.status}`);
        }

        const products = await response.json();

        productsList.replaceChildren();

        if (products.length === 0) {
            const emptyMessage = document.createElement("p");
            emptyMessage.textContent = "Товаров пока нет.";
            productsList.append(emptyMessage);
            return;
        }

        for (const product of products) {
            const card = document.createElement("article");
            card.className = "product-card";

            const title = document.createElement("h3");
            title.textContent = product.name;

            const article = document.createElement("p");
            article.textContent = `Артикул: ${product.article}`;

            const quantity = document.createElement("p");
            quantity.textContent = `Количество: ${product.quantity}`;

            card.append(title, article, quantity);
            productsList.append(card);
        }
    } catch (error) {
        productsList.replaceChildren();

        const errorMessage = document.createElement("p");
        errorMessage.className = "error-message";
        errorMessage.textContent = error.message;

        productsList.append(errorMessage);
    }
}

loginForm.addEventListener("submit", login);
logoutButton.addEventListener("click", logout);
refreshButton.addEventListener("click", loadProducts);

loadProducts();