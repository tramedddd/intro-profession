SELECT p.product_name, p.aisle, p.department, p.department_rus,
       COUNT(*) AS order_count
FROM orders AS o
JOIN orders_prior AS op ON op.order_id = o.order_id
JOIN products AS p ON p.product_id = op.product_id
WHERE o.user_id = :user_id AND o.eval_set = 'prior'
GROUP BY p.product_id, p.product_name, p.aisle, p.department, p.department_rus
ORDER BY order_count DESC, p.product_name, p.product_id
LIMIT 10;
