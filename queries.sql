-- SQLite. analysis.py loads the raw CSVs as text and the cost sheet as numbers.
CREATE TABLE unique_rows AS SELECT * FROM (SELECT *,row_number() OVER (PARTITION BY order_id ORDER BY source_system,rowid) rn FROM orders) WHERE rn=1;
CREATE TABLE refunds AS SELECT replace(order_id,'-R','') id,-sum(gmv) refund
 FROM unique_rows WHERE status='REFUNDED' AND is_test='False' GROUP BY 1;
CREATE TABLE clean AS
 SELECT o.order_id,o.customer_id,o.store_id,s.city,
 CASE WHEN created_at LIKE '%Z' THEN datetime(created_at,'+330 minutes')
 ELSE datetime(created_at) END ist,
 o.gmv*1.0 gmv,discount*1.0 discount,delivery_fee*1.0 fee,
 delivered_minutes*1.0<=promised_minutes*1.0 ontime,coalesce(refund,0) refund
 FROM unique_rows o JOIN stores s USING(store_id)
 LEFT JOIN refunds r ON r.id=o.order_id
 WHERE status='DELIVERED' AND is_test='False';
CREATE UNIQUE INDEX checked ON clean(order_id);
CREATE TABLE post AS
 SELECT c.*, CASE WHEN hour*1<4 THEN 'Night' ELSE 'Day' END period,
 margin*(gmv-discount)+fee-rider_cost_per_order-pack variable
 FROM clean c JOIN cost_rider_by_hour ON hour*1=strftime('%H',ist)*1
 CROSS JOIN costs WHERE ist>='2026-09-28';
-- One expense per enabled store per calendar night. The empty nights
-- contribute expense but zero orders. This preserves city and network totals.
CREATE TABLE ledger AS
 SELECT city,period,order_id,variable,0 fixed_cost,gmv,ontime,refund FROM post
 UNION ALL
 SELECT city,'Night',NULL,0,fixed,0,0,0 FROM stores CROSS JOIN costs
 CROSS JOIN (WITH RECURSIVE dates(d) AS (SELECT '2026-09-28'
 UNION ALL SELECT date(d,'+1 day') FROM dates WHERE d<'2026-11-22')
 SELECT d FROM dates) WHERE night_enabled='True';
-- Q01 Clean deliveries / 16 weeks
SELECT count(*) orders FROM clean;
-- Q02 Net GMV by city / INR
SELECT city,round(sum(gmv-refund),2) net_gmv FROM post GROUP BY city ORDER BY 2 DESC;
-- Q03 Night share / %
SELECT round(100.0*avg(period='Night'),2) share_pct FROM post;
-- Q04 Average order value / INR
SELECT period,round(avg(gmv),2) aov FROM post GROUP BY period;
-- Q05 On time / %
SELECT period,round(100*avg(ontime),2) on_time_pct FROM post GROUP BY period;
-- Q06 Contribution per delivery / INR
SELECT period,round(sum(variable-fixed_cost)/count(order_id),2) cm FROM ledger GROUP BY period;
-- Q07 Lowest night contribution / INR per delivery
SELECT city,round(sum(variable-fixed_cost)/count(order_id),2) cm FROM ledger
WHERE period='Night' GROUP BY city ORDER BY cm LIMIT 1;
-- Q08 Repeat night buyers / %
WITH buyers AS (SELECT customer_id,count(*) n FROM post WHERE period='Night' GROUP BY customer_id)
SELECT round(100*avg(n>=2),2) repeat_pct FROM buyers;
-- Q09 Refunded share of GMV / %
SELECT period,round(100*sum(refund)/sum(gmv),2) refund_pct FROM post GROUP BY period;
-- Q10 Duplicate IDs removed
SELECT (SELECT count(*) FROM orders)-(SELECT count(*) FROM unique_rows) duplicates;
-- Q11 UTC rows before cleaning
SELECT count(*) utc_rows FROM orders WHERE created_at LIKE '%Z';
-- Q12 Night orders per assigned user and lift
WITH arms AS (
 SELECT experiment_group,count(p.order_id)*1.0/count(distinct a.customer_id) rate
 FROM experiment_assignment a LEFT JOIN post p
 ON a.customer_id=p.customer_id AND p.period='Night' GROUP BY 1)
SELECT round(f.rate,6) free_delivery,round(c.rate,6) control,
round(100*(f.rate/c.rate-1),2) lift_pct FROM arms f,arms c
WHERE f.experiment_group='free_delivery' AND c.experiment_group='control';
