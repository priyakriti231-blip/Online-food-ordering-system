from decimal import Decimal
from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash
)
import mysql.connector
from mysql.connector import Error
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from config import Config
app = Flask(__name__)
app.config.from_object(Config)
# --------------------------------
# DATABASE CONNECTION
# --------------------------------
def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host=app.config["MYSQL_HOST"],
            user=app.config["MYSQL_USER"],
            password=app.config["MYSQL_PASSWORD"],
            database=app.config["MYSQL_DATABASE"]
        )

        return connection

    except Error as e:
        print("Database Error:", e)
        return None
# --------------------------------
# HOME PAGE
# --------------------------------
@app.route("/")
def home():
    return render_template("index.html")
# --------------------------------
# USER REGISTRATION
# --------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please fill all fields.", "error")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "error")
            return redirect(url_for("register"))

        connection = get_db_connection()

        if connection is None:
            flash("Database connection failed.", "error")
            return redirect(url_for("register"))

        cursor = connection.cursor(dictionary=True)

        try:
            # Check existing email
            cursor.execute(
                "SELECT id FROM users WHERE email = %s",
                (email,)
            )

            existing_user = cursor.fetchone()

            if existing_user:
                flash("Email already registered.", "error")
                return redirect(url_for("register"))

            hashed_password = generate_password_hash(password)

            # Insert new user
            cursor.execute(
                """
                INSERT INTO users
                (full_name, email, password_hash)
                VALUES (%s, %s, %s)
                """,
                (name, email, hashed_password)
            )

            user_id = cursor.lastrowid

            # Insert preferences
            cursor.execute(
                """
                INSERT INTO preferences
                (user_id, food_type, favorite_category, budget)
                VALUES (%s, %s, %s, %s)
                """,
                (user_id, "both", "All", 300)
            )

            connection.commit()

            flash(
                "Registration successful! Please login.",
                "success"
            )

            return redirect(url_for("login"))

        except Exception as e:
            connection.rollback()
            print("REGISTRATION ERROR:", type(e).__name__)
            print("ERROR DETAILS:", str(e))

            flash("Registration failed. Please try again.", "error")

        finally:
            cursor.close()
            connection.close()

    return render_template("register.html")
# --------------------------------
# USER LOGIN
# --------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        connection = get_db_connection()

        if connection is None:
            flash("Database connection failed.", "error")
            return redirect(url_for("login"))

        cursor = connection.cursor(dictionary=True)

        try:
            cursor.execute(
                """
                SELECT id, full_name, email, password_hash
                FROM users
                WHERE email = %s
                """,
                (email,)
            )

            user = cursor.fetchone()

            if user and check_password_hash(
                user["password_hash"], password
            ):

                session.clear()

                session["user_id"] = user["id"]
                session["name"] = user["full_name"]

                flash("Welcome to SmartBite!", "success")

                return redirect(url_for("dashboard"))

            else:
                flash("Invalid email or password.", "error")

        except Error as e:
            print("LOGIN ERROR:", e)
            flash("Login failed. Please try again.", "error")

        finally:
            cursor.close()
            connection.close()

    return render_template("login.html")

# --------------------------------
# USER LOGOUT
# --------------------------------
@app.route("/logout")
def logout():

    session.clear()

    flash("You have logged out successfully.", "success")

    return redirect(url_for("login"))
# --------------------------------
# DATABASE TEST
# --------------------------------
@app.route("/db-test")
def db_test():

    connection = get_db_connection()

    if connection is None:
        return "Database connection failed!"

    cursor = connection.cursor()

    try:
        cursor.execute("SELECT COUNT(*) FROM restaurants")
        result = cursor.fetchone()

        return f"Database connected! Restaurants: {result[0]}"

    finally:
        cursor.close()
        connection.close()
# --------------------------------
# USER DASHBOARD
# --------------------------------
@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template("dashboard.html")

# --------------------------------
# USER FOOD PREFERENCES
# --------------------------------

@app.route("/preferences", methods=["GET", "POST"])
def preferences():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("dashboard"))

    cursor = connection.cursor(dictionary=True)

    try:
        user_id = session["user_id"]

        if request.method == "POST":

            food_type = request.form.get("food_type")
            favorite_category = request.form.get("favorite_category")
            budget = request.form.get("budget")

            if not food_type or not favorite_category or not budget:
                flash("Please fill all preferences.", "error")
                return redirect(url_for("preferences"))

            try:
                budget = float(budget)
                if budget <= 0:
                    raise ValueError
            except ValueError:
                flash("Please enter a valid budget.", "error")
                return redirect(url_for("preferences"))

            cursor.execute(
                """
                SELECT user_id FROM preferences
                WHERE user_id = %s
                """,
                (user_id,)
            )

            existing = cursor.fetchone()

            if existing:
                cursor.execute(
                    """
                    UPDATE preferences
                    SET food_type = %s,
                        favorite_category = %s,
                        budget = %s
                    WHERE user_id = %s
                    """,
                    (food_type, favorite_category, budget, user_id)
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO preferences
                    (user_id, food_type, favorite_category, budget)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (user_id, food_type, favorite_category, budget)
                )

            connection.commit()

            flash("Preferences saved successfully!", "success")
            return redirect(url_for("dashboard"))

        cursor.execute(
            """
            SELECT food_type, favorite_category, budget
            FROM preferences
            WHERE user_id = %s
            """,
            (user_id,)
        )

        user_preferences = cursor.fetchone()

        return render_template(
            "preferences.html",
            preferences=user_preferences
        )

    except Error as e:
        connection.rollback()
        print("PREFERENCES ERROR:", e)
        flash("Unable to save preferences.", "error")
        return redirect(url_for("dashboard"))

    finally:
        cursor.close()
        connection.close()
# --------------------------------
# SMART FOOD RECOMMENDATIONS
# --------------------------------

@app.route("/recommendations")
def recommendations():

    if "user_id" not in session:
        return redirect(url_for("login"))

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for("dashboard"))

    cursor = connection.cursor(dictionary=True)

    try:
        user_id = session["user_id"]

        # Get user's food preferences
        cursor.execute(
            """
            SELECT food_type, favorite_category, budget
            FROM preferences
            WHERE user_id = %s
            """,
            (user_id,)
        )

        user_pref = cursor.fetchone()

        if not user_pref:
            flash("Please set your food preferences first.", "error")
            return redirect(url_for("preferences"))

        # Get personalized food recommendations
        cursor.execute(
            """
            SELECT
                f.food_id,
                f.food_name,
                f.category,
                f.food_type,
                f.price,
                f.rating,
                f.popularity,
                f.image,
                r.restaurant_name,
                r.location,

                (
                    CASE
                        WHEN p.favorite_category = 'All'
                        OR f.category = p.favorite_category
                        THEN 40
                        ELSE 0
                    END
                    + (f.rating * 10)
                    + f.popularity
                ) AS recommendation_score

            FROM food_items f

            JOIN restaurants r
                ON f.restaurant_id = r.restaurant_id

            JOIN preferences p
                ON p.user_id = %s

            WHERE
                (
                    p.food_type = 'both'
                    OR f.food_type = p.food_type
                )
                AND f.price <= p.budget

            ORDER BY
                recommendation_score DESC,
                f.rating DESC

            LIMIT 12
            """,
            (user_id,)
        )

        recommended_foods = cursor.fetchall()

        return render_template(
            "recommendations.html",
            foods=recommended_foods,
            preferences=user_pref
        )

    except Error as e:
        print("RECOMMENDATION ERROR:", e)
        flash("Unable to load recommendations.", "error")
        return redirect(url_for("dashboard"))

    finally:
        cursor.close()
        connection.close()

@app.route('/compare_restaurants')
def compare_restaurants():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for('home'))

    cursor = connection.cursor(dictionary=True)

    query = """
        SELECT
            r.restaurant_id,
            r.restaurant_name,
            r.location,
            COUNT(f.food_id) AS total_food_items,
            MIN(f.price) AS lowest_price,
            MAX(f.price) AS highest_price,
            ROUND(AVG(f.rating), 1) AS average_rating,
            SUM(f.popularity) AS total_popularity
        FROM restaurants r
        LEFT JOIN food_items f
        ON r.restaurant_id = f.restaurant_id
        GROUP BY
            r.restaurant_id,
            r.restaurant_name,
            r.location
        ORDER BY average_rating DESC
    """

    cursor.execute(query)
    restaurants = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        'compare_restaurants.html',
        restaurants=restaurants
    )

@app.route('/offers')
def offers():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for('home'))

    cursor = connection.cursor(dictionary=True)

    query = """
        SELECT
            o.offer_id,
            o.discount_percent,
            o.max_discount,
            o.min_order,
            o.coupon_code,
            o.valid_until,
            r.restaurant_name,
            r.location
        FROM offers o
        JOIN restaurants r
        ON o.restaurant_id = r.restaurant_id
        WHERE o.is_active = TRUE
        AND (
            o.valid_until IS NULL
            OR o.valid_until >= CURDATE()
        )
        ORDER BY o.discount_percent DESC
    """

    cursor.execute(query)
    offers_list = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        'offers.html',
        offers=offers_list
    )

@app.route('/add_to_cart/<int:food_id>', methods=['POST'])
def add_to_cart(food_id):

    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for('recommendations'))

    cursor = connection.cursor(dictionary=True)

    # Check whether food exists
    cursor.execute(
        "SELECT food_id FROM food_items WHERE food_id = %s",
        (food_id,)
    )

    food = cursor.fetchone()

    if not food:
        cursor.close()
        connection.close()
        flash("Food item not found.", "error")
        return redirect(url_for('recommendations'))

    # Insert food or increase existing quantity
    cursor.execute("""
        INSERT INTO cart (user_id, food_id, quantity)
        VALUES (%s, %s, 1)
        ON DUPLICATE KEY UPDATE quantity = quantity + 1
    """, (user_id, food_id))

    connection.commit()

    cursor.close()
    connection.close()

    flash("Food added to cart successfully!", "success")

    return redirect(url_for('view_cart'))

@app.route('/cart')
def view_cart():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for('home'))

    cursor = connection.cursor(dictionary=True)

    query = """
        SELECT
            c.cart_id,
            c.quantity,
            f.food_id,
            f.food_name,
            f.category,
            f.price,
            r.restaurant_name,
            (f.price * c.quantity) AS subtotal
        FROM cart c
        JOIN food_items f
            ON c.food_id = f.food_id
        LEFT JOIN restaurants r
            ON f.restaurant_id = r.restaurant_id
        WHERE c.user_id = %s
        ORDER BY c.added_at DESC
    """

    cursor.execute(query, (user_id,))

    cart_items = cursor.fetchall()

    total_bill = sum(
        (item['price'] or 0) * item['quantity']
        for item in cart_items
    )

    cursor.close()
    connection.close()

    return render_template(
        'cart.html',
        cart_items=cart_items,
        total_bill=total_bill
    )

@app.route('/update_cart/<int:cart_id>/<action>',
           methods=['POST'])
def update_cart(cart_id, action):

    if 'user_id' not in session:
        return redirect(url_for('login'))

    if action not in ['increase', 'decrease']:
        return redirect(url_for('view_cart'))

    user_id = session['user_id']

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for('view_cart'))

    cursor = connection.cursor()

    if action == 'increase':

        cursor.execute("""
            UPDATE cart
            SET quantity = quantity + 1
            WHERE cart_id = %s AND user_id = %s
        """, (cart_id, user_id))

    else:

        cursor.execute("""
            DELETE FROM cart
            WHERE cart_id = %s
            AND user_id = %s
            AND quantity = 1
        """, (cart_id, user_id))

        if cursor.rowcount == 0:
            cursor.execute("""
                UPDATE cart
                SET quantity = quantity - 1
                WHERE cart_id = %s
                AND user_id = %s
                AND quantity > 1
            """, (cart_id, user_id))

    connection.commit()

    cursor.close()
    connection.close()

    return redirect(url_for('view_cart'))

@app.route('/remove_from_cart/<int:cart_id>',
           methods=['POST'])
def remove_from_cart(cart_id):

    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for('view_cart'))

    cursor = connection.cursor()

    cursor.execute("""DELETE FROM cart WHERE cart_id = %s AND user_id = %s""", (cart_id, user_id))

    connection.commit()

    cursor.close()
    connection.close()

    flash("Food removed from cart.", "success")

    return redirect(url_for('view_cart'))

# --------------------------------
# CHECKOUT
# --------------------------------

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    user_id = session['user_id']

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for('view_cart'))

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                c.food_id,
                c.quantity,
                f.food_name,
                f.price,
                r.restaurant_name
            FROM cart c
            JOIN food_items f
                ON c.food_id = f.food_id
            LEFT JOIN restaurants r
                ON f.restaurant_id = r.restaurant_id
            WHERE c.user_id = %s
        """, (user_id,))

        cart_items = cursor.fetchall()

        if not cart_items:
            flash("Your cart is empty.", "error")
            return redirect(url_for('view_cart'))

        total_amount = sum(
            Decimal(str(item['price'])) * item['quantity']
            for item in cart_items
        )

        if request.method == 'POST':

            address = request.form.get(
                'delivery_address', ''
            ).strip()

            phone = request.form.get(
                'phone', ''
            ).strip()

            if not address or not phone:
                flash("Please enter delivery details.", "error")
                return redirect(url_for('checkout'))

            if not phone.isdigit() or len(phone) != 10:
                flash("Enter a valid 10-digit phone number.", "error")
                return redirect(url_for('checkout'))

            cursor.execute("""
                INSERT INTO orders
                (user_id, total_amount, delivery_address, phone)
                VALUES (%s, %s, %s, %s)
            """, (
                user_id,
                total_amount,
                address,
                phone
            ))

            order_id = cursor.lastrowid

            for item in cart_items:

                cursor.execute("""
                    INSERT INTO order_items
                    (order_id, food_id, quantity, price)
                    VALUES (%s, %s, %s, %s)
                """, (
                    order_id,
                    item['food_id'],
                    item['quantity'],
                    item['price']
                ))

            cursor.execute(
                "DELETE FROM cart WHERE user_id = %s",
                (user_id,)
            )

            connection.commit()

            return redirect(
                url_for('order_confirmation',
                        order_id=order_id)
            )

        return render_template(
            'checkout.html',
            cart_items=cart_items,
            total_amount=total_amount
        )

    except Exception as e:
        connection.rollback()
        print("CHECKOUT ERROR:", e)
        flash("Unable to place order. Please try again.", "error")
        return redirect(url_for('view_cart'))

    finally:
        cursor.close()
        connection.close()

# --------------------------------
# ORDER CONFIRMATION
# --------------------------------

@app.route('/order_confirmation/<int:order_id>')
def order_confirmation(order_id):

    if 'user_id' not in session:
        return redirect(url_for('login'))

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for('dashboard'))

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT *
            FROM orders
            WHERE order_id = %s AND user_id = %s
        """, (order_id, session['user_id']))

        order = cursor.fetchone()

        if not order:
            flash("Order not found.", "error")
            return redirect(url_for('dashboard'))

        cursor.execute("""
            SELECT
                oi.quantity,
                oi.price,
                f.food_name,
                r.restaurant_name
            FROM order_items oi
            JOIN food_items f
                ON oi.food_id = f.food_id
            LEFT JOIN restaurants r
                ON f.restaurant_id = r.restaurant_id
            WHERE oi.order_id = %s
        """, (order_id,))

        items = cursor.fetchall()

        return render_template(
            'order_confirmation.html',
            order=order,
            items=items
        )

    finally:
        cursor.close()
        connection.close()

# --------------------------------
# ORDER HISTORY
# --------------------------------

@app.route('/order_history')
def order_history():

    if 'user_id' not in session:
        return redirect(url_for('login'))

    connection = get_db_connection()

    if connection is None:
        flash("Database connection failed.", "error")
        return redirect(url_for('dashboard'))

    cursor = connection.cursor(dictionary=True)

    try:
        # Fetch all orders of the logged-in user
        cursor.execute("""
            SELECT *
            FROM orders
            WHERE user_id = %s
            ORDER BY order_date DESC
        """, (session['user_id'],))

        orders = cursor.fetchall()

        # Fetch food items belonging to each order
        for order in orders:

            cursor.execute("""
                SELECT
                    oi.food_id,
                    oi.quantity,
                    oi.price,
                    fi.food_name,
                    fi.image
                FROM order_items oi
                JOIN food_items fi
                    ON oi.food_id = fi.food_id
                WHERE oi.order_id = %s
            """, (order['order_id'],))

            order['items'] = cursor.fetchall()

        return render_template(
            'order_history.html',
            orders=orders
        )

    finally:
        cursor.close()
        connection.close()

# --------------------------------
# RUN APPLICATION
# --------------------------------
if __name__ == "__main__":
    app.run(debug=True)