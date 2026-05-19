import streamlit as st
from db import get_products, get_suppliers, in_orders, delete_product
import os
from PIL import Image

def page_products():
    user = st.session_state.get("user")
    st.set_page_config(page_title="Товары", layout="wide")

    col1, col2, col3 = st.columns([1, 1, 2])  
    with col1:
        try:
            st.image("import/Icon.png", width=60)
        except:
            st.write("Картинка")
    with col2:
        st.title("Каталог товаров")
    with col3:
        subcol1, subcol2 = st.columns(2)
        with subcol1:
            if user["role"] in ("Менеджер", "Администратор", "Клиент"):
                if st.button("Заказы", use_container_width=True):
                    st.session_state.page = "orders"
                    st.rerun()
        with subcol2:
            st.write(f"{user['full_name']} ({user['role']})")
            if st.button("Выход", use_container_width=True):
                st.session_state.clear()
                st.rerun()

    if "search" not in st.session_state:
        st.session_state.search = ""
    if "supplier" not in st.session_state:
        st.session_state.supplier = "Все поставщики"
    if "discount_range" not in st.session_state:
        st.session_state.discount_range = ""
    if "sort_by" not in st.session_state:
        st.session_state.sort_by = ""
    if "sort_order" not in st.session_state:
        st.session_state.sort_order = "asc"

    # Фильтры только для менеджера и админа
    if user["role"] in ("Менеджер", "Администратор"):
        with st.expander("Поиск и фильтры", expanded=True):
            c1, c2, c3, c4 = st.columns(4)
            st.session_state.search = c1.text_input("Поиск", value=st.session_state.search, placeholder="название, артикул, описание...")
            suppliers = ["Все поставщики"] + get_suppliers()
            idx = suppliers.index(st.session_state.supplier) if st.session_state.supplier in suppliers else 0
            st.session_state.supplier = c2.selectbox("Поставщик", suppliers, index=idx)
            discount_options = ["", "0-12.99", "13-19", "19+"]
            idx2 = discount_options.index(st.session_state.discount_range) if st.session_state.discount_range in discount_options else 0
            st.session_state.discount_range = c3.selectbox("Скидка", discount_options, index=idx2)
            sort_options = {"Название (А-Я)": ("", "asc"), "Цена (возр.)": ("price", "asc"), "Цена (убыв.)": ("price", "desc"),
                            "Наличие (возр.)": ("stock", "asc"), "Наличие (убыв.)": ("stock", "desc")}
            sort_label = c4.selectbox("Сортировка", list(sort_options.keys()))
            st.session_state.sort_by, st.session_state.sort_order = sort_options[sort_label]

            if user["role"] == "Администратор" and c4.button("Добавить товар", use_container_width=True):
                if st.session_state.get("editing_open"):
                    st.warning("Окно редактирования уже открыто. Закройте его сначала.")
                else:
                    st.session_state.edit_article = None
                    st.session_state.editing_open = True
                    st.session_state.page = "form"
                    st.rerun()
    else:
        # Клиент и гость поиск отключён
        st.session_state.search = ""
        st.session_state.supplier = "Все поставщики"
        st.session_state.discount_range = ""

    # Получение товаров
    products = get_products(
        search=st.session_state.search,
        supplier=st.session_state.supplier,
        sort_by=st.session_state.sort_by,
        sort_order=st.session_state.sort_order,
        discount_range=st.session_state.discount_range
    )

    if not products:
        st.info("Товары не найдены")
        if user["role"] == "Администратор" and st.button("Добавить первый товар"):
            if not st.session_state.get("editing_open"):
                st.session_state.edit_article = None
                st.session_state.editing_open = True
                st.session_state.page = "form"
                st.rerun()
        return

    # Вывод товаров
    for p in products:
        bg_color = "white"
        if p.get("stock_quantity", 0) == 0:
            bg_color = "#f0f0f0"
        elif p.get("discount", 0) > 25:
            bg_color = "#23E1EF"

        final_price = p["price"] * (1 - p.get("discount", 0) / 100)
        img_path = p.get("photo_url")
        if not img_path or not os.path.exists(img_path):
            img_path = "import/picture.png"

        with st.container():
            st.markdown(f'<div style="background-color: {bg_color}; padding: 10px; border-radius: 8px; margin-bottom: 10px;">', unsafe_allow_html=True)
            cols = st.columns([1, 3, 2, 1])
            with cols[0]:
                try:
                    img = Image.open(img_path)
                    st.image(img, width=100)
                except:
                    st.image("import/picture.png", width=100)
            with cols[1]:
                st.markdown(f"**{p['name']}**")
                st.caption(f"Артикул: `{p['article']}` | Категория: {p.get('category') or '—'}")
                st.caption(f"Описание: {p.get('description', '')[:120] + '…' if p.get('description') else ''}")
                st.caption(f"Производитель: {p.get('manufacturer') or '—'} | Поставщик: {p.get('supplier') or '—'}")
            with cols[2]:
                if p.get("discount", 0) > 0:
                    st.markdown(
                        f"<span style='text-decoration: line-through; color: red;'>{p['price']:.2f} ₽</span> "
                        f"<span style='color: black; font-weight: bold;'>{final_price:.2f} ₽</span>",
                        unsafe_allow_html=True
                    )
                    st.caption(f"Скидка {p['discount']}%")
                else:
                    st.markdown(f"<b>{p['price']:.2f} ₽</b>", unsafe_allow_html=True)
                st.write(f"Ед. изм.: {p['unit']}")
                stock = p.get("stock_quantity", 0)
                if stock > 0:
                    st.success(f"На складе: {stock} {p['unit']}")
                else:
                    st.error("Нет в наличии")
            with cols[3]:
                if user["role"] == "Администратор":
                    if st.button("Редактировать", key=f"e_{p['article']}"):
                        if st.session_state.get("editing_open"):
                            st.warning("Окно редактирования уже открыто")
                        else:
                            st.session_state.edit_article = p['article']
                            st.session_state.editing_open = True
                            st.session_state.page = "form"
                            st.rerun()
                    if st.button("Удалить", key=f"d_{p['article']}"):
                        if in_orders(p['article']):
                            st.warning("Товар есть в заказах — нельзя удалить")
                        else:
                            ok, photo_path = delete_product(p['article'])
                            if ok:
                                if photo_path and os.path.exists(photo_path) and photo_path != "import/picture.png":
                                    os.remove(photo_path)
                                st.success("Товар удалён")
                                st.rerun()
                            else:
                                st.error(photo_path)
            st.markdown('</div>', unsafe_allow_html=True)
