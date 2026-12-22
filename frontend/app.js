const productsList = document.getElementById("products-list");
const refreshButton = document.getElementById("refresh-button");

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

refreshButton.addEventListener("click", loadProducts);

loadProducts();