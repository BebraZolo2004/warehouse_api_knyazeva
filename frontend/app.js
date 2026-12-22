const productsList = document.getElementById("products-list");
const refreshButton = document.getElementById("refresh-button");

const loginForm = document.getElementById("login-form");
const authStatus = document.getElementById("auth-status");
const logoutButton = document.getElementById("logout-button");

const createProductPanel = document.getElementById("create-product-panel");
const createProductForm = document.getElementById("create-product-form");
const createMessage = document.getElementById("create-message");

const editProductPanel = document.getElementById("edit-product-panel");
const editProductForm = document.getElementById("edit-product-form");
const editMessage = document.getElementById("edit-message");
const cancelEditButton = document.getElementById("cancel-edit-button");

let accessToken = null;
let currentUser = null;
let editingProductId = null;

function showAuthStatus(message, isError = false) {
    authStatus.textContent = message;
    authStatus.className = isError ? "error-message" : "";
}

function showCreateMessage(message, isError = false) {
    createMessage.textContent = message;
    createMessage.className = isError ? "error-message" : "";
}

function showEditMessage(message, isError = false) {
    editMessage.textContent = message;
    editMessage.className = isError ? "error-message" : "";
}

async function getErrorMessage(response) {
    try {
        const data = await response.json();
        return data.detail || data.error || `Ошибка: ${response.status}`;
    } catch {
        return `Ошибка: ${response.status}`;
    }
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

        currentUser = user;

        showAuthStatus(
            `Вы вошли как ${user.username} (${user.role}).`
        );

        loginForm.hidden = true;
        logoutButton.hidden = false;
        createProductPanel.hidden = false;

        await loadProducts();
    } catch (error) {
        accessToken = null;
        currentUser = null;
        showAuthStatus(error.message, true);
    }
}

function logout() {
    accessToken = null;
    currentUser = null;
    editingProductId = null;

    loginForm.reset();
    loginForm.hidden = false;
    logoutButton.hidden = true;
    createProductPanel.hidden = true;
    editProductPanel.hidden = true;

    createProductForm.reset();
    editProductForm.reset();

    showCreateMessage("");
    showEditMessage("");
    showAuthStatus("Вы не авторизованы.");

    loadProducts();
}

// Создание товара
async function createProduct(event) {
    event.preventDefault();

    const product = {
        name: document.getElementById("product-name").value,
        article: document.getElementById("product-article").value,
        quantity: Number(document.getElementById("product-quantity").value)
    };

    try {
        const response = await fetch("/api/products", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${accessToken}`
            },
            body: JSON.stringify(product)
        });

        if (!response.ok) {
            throw new Error(await getErrorMessage(response));
        }

        createProductForm.reset();
        showCreateMessage("Товар успешно добавлен.");

        await loadProducts();
    } catch (error) {
        showCreateMessage(error.message, true);
    }
}

// Открытие формы редактирования
function openEditForm(product) {
    editingProductId = product.id;

    document.getElementById("edit-product-name").value = product.name;
    document.getElementById("edit-product-article").value = product.article;
    document.getElementById("edit-product-quantity").value = product.quantity;

    showEditMessage("");
    editProductPanel.hidden = false;
    editProductPanel.scrollIntoView({ behavior: "smooth" });
}

// Закрытие формы редактирования
function closeEditForm() {
    editingProductId = null;
    editProductForm.reset();
    editProductPanel.hidden = true;
    showEditMessage("");
}

// Сохранение изменений товара
async function editProduct(event) {
    event.preventDefault();

    if (editingProductId === null) {
        return;
    }

    const product = {
        name: document.getElementById("edit-product-name").value,
        article: document.getElementById("edit-product-article").value,
        quantity: Number(document.getElementById("edit-product-quantity").value)
    };

    try {
        const response = await fetch(`/api/products/${editingProductId}`, {
            method: "PATCH",
            headers: {
                "Content-Type": "application/json",
                "Authorization": `Bearer ${accessToken}`
            },
            body: JSON.stringify(product)
        });

        if (!response.ok) {
            throw new Error(await getErrorMessage(response));
        }

        closeEditForm();
        await loadProducts();
    } catch (error) {
        showEditMessage(error.message, true);
    }
}

// Удаление товара
async function deleteProduct(productId) {
    if (!confirm("Вы действительно хотите удалить этот товар?")) {
        return;
    }

    try {
        const response = await fetch(`/api/products/${productId}`, {
            method: "DELETE",
            headers: {
                "Authorization": `Bearer ${accessToken}`
            }
        });

        if (!response.ok) {
            throw new Error(await getErrorMessage(response));
        }

        if (editingProductId === productId) {
            closeEditForm();
        }

        await loadProducts();
    } catch (error) {
        const errorMessage = document.createElement("p");
        errorMessage.className = "error-message";
        errorMessage.textContent = error.message;

        productsList.prepend(errorMessage);
    }
}

async function loadProducts() {
    productsList.replaceChildren();

    const loading = document.createElement("p");
    loading.textContent = "Загрузка товаров...";
    productsList.append(loading);

    try {
        const response = await fetch("/api/products?limit=100");

        if (!response.ok) {
            throw new Error(await getErrorMessage(response));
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

            const canModify = currentUser && (
                currentUser.role === "admin" ||
                product.owner_id === currentUser.id
            );

            if (canModify) {
                const editButton = document.createElement("button");
                editButton.type = "button";
                editButton.textContent = "Редактировать";

                editButton.addEventListener("click", () => {
                    openEditForm(product);
                });

                card.append(editButton);

                const deleteButton = document.createElement("button");
                deleteButton.type = "button";
                deleteButton.textContent = "Удалить";

                deleteButton.addEventListener("click", () => {
                    deleteProduct(product.id);
                });

                card.append(deleteButton);
            }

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
createProductForm.addEventListener("submit", createProduct);
editProductForm.addEventListener("submit", editProduct);
cancelEditButton.addEventListener("click", closeEditForm);
refreshButton.addEventListener("click", loadProducts);

loadProducts();