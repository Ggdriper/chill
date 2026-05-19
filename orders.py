import streamlit as st
from db import get_orders, get_order_items, update_order_status, delete_order

def page_orders():
    user = st.session_state.get("user")
    st.set_page_config(page_title="Заказы", layout="wide")

    col1, col2, col3 = st.columns([1, 3, 1])
    with col1:
        st.image("import/Icon.png", width=60)
    with col2:
        st.title("Управление заказами")
    with col3:
        st.write(f"{user['full_name']} ({user['role']})")
        if st.button("Выход"):
            st.session_state.clear()
            st.rerun()
            
    orders = get_orders(user_id=user["id"], role=user["role"])

    if not orders:
        st.info("Нет заказов")
        if st.button("Назад к товарам"):
            st.session_state.page = "products"
            st.rerun()
        return
    
    statuses = ["новый", "в обработке", "доставлен"]

    for order in orders:
        date_part = order['order_date'][:19] if order['order_date'] else "дата неизвестна"
        total_val = order['total'] if order['total'] is not None else 0.0
        with st.expander(f"Заказ №{order['id']} от {date_part} | Статус: {order['status']} | Сумма: {total_val:.2f} ₽"):
            items = get_order_items(order["id"])
            if items:
                item_data = []
                for it in items:
                    item_data.append({
                        "Товар": f"{it['name']} ({it['article']})",
                        "Кол-во": it['quantity'],
                        "Цена за шт.": it['price_at_time'],
                        "Сумма": it['quantity'] * it['price_at_time']
                    })
                st.dataframe(item_data, use_container_width=True)
            else:
                st.write("Нет позиций")

            if user["role"] in ("Менеджер", "Администратор"):
                default_index = statuses.index(order['status']) if order['status'] in statuses else 0
                new_status = st.selectbox(f"Изменить статус заказа {order['id']}", statuses, index=default_index, key=f"status_{order['id']}")
                if st.button("Сохранить статус", key=f"save_{order['id']}"):
                    update_order_status(order["id"], new_status)
                    st.success("Статус обновлён")
                    st.rerun()
                if st.button("Удалить заказ", key=f"del_{order['id']}"):
                    ok, msg = delete_order(order["id"])
                    if ok:
                        st.success("Заказ удалён")
                        st.rerun()
                    else:
                        st.error(msg)

    if st.button("Назад к товарам"):
        st.session_state.page = "products"
        st.rerun()