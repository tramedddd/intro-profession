SELECT EXISTS (
    SELECT 1
    FROM orders
    WHERE user_id = :user_id
) AS user_exists;
