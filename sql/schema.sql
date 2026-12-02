DROP DATABASE IF EXISTS optworkbench;
CREATE DATABASE optworkbench;
USE optworkbench;

CREATE TABLE events (
    id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    region     VARCHAR(10) NOT NULL,
    ts         DATETIME(3) NOT NULL,
    value      DECIMAL(12,2) NOT NULL,
    category   VARCHAR(20) NOT NULL,
    PRIMARY KEY (id),
    KEY idx_region_ts (region, ts),
    KEY idx_ts (ts),
    KEY idx_category (category)
) ENGINE=InnoDB;

CREATE TABLE event_tags (
    id         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    event_id   BIGINT UNSIGNED NOT NULL,
    tag        VARCHAR(30) NOT NULL,
    weight     DECIMAL(6,2) NOT NULL,
    PRIMARY KEY (id),
    KEY idx_event_id (event_id),
    KEY idx_tag (tag),
    CONSTRAINT fk_event_tags_event FOREIGN KEY (event_id) REFERENCES events(id)
) ENGINE=InnoDB;

CREATE TABLE daily_summary (
    event_date DATE NOT NULL,
    region     VARCHAR(10) NOT NULL,
    cnt        BIGINT UNSIGNED NOT NULL,
    total_val  DECIMAL(20,2) NOT NULL,
    PRIMARY KEY (event_date, region),
    KEY idx_date (event_date)
) ENGINE=InnoDB;
