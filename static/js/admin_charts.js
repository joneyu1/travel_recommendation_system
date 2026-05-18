(function () {
    var SVG_NS = "http://www.w3.org/2000/svg";
    var reducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var chartTooltip = null;
    var palette = [
        "#008f5b",
        "#00aa6c",
        "#18b981",
        "#2fbd83",
        "#14a99a",
        "#0f8f83",
        "#76a82f",
        "#9ac34a",
        "#70808c",
        "#a7b2ba"
    ];

    function onReady(callback) {
        if (document.readyState === "loading") {
            document.addEventListener("DOMContentLoaded", callback);
            return;
        }
        callback();
    }

    function createSvgElement(tagName, className) {
        var element = document.createElementNS(SVG_NS, tagName);
        if (className) {
            element.setAttribute("class", className);
        }
        return element;
    }

    function readChartData(sourceId) {
        var source = document.getElementById(sourceId || "");
        if (!source) {
            return [];
        }
        try {
            return JSON.parse(source.textContent || "[]");
        } catch (error) {
            return [];
        }
    }

    function normalizeChartData(data, limit) {
        if (!Array.isArray(data)) {
            return [];
        }
        return data
            .map(function (item, index) {
                var count = Number(item && item.count);
                var normalized = {
                    name: String((item && item.name) || "未标注"),
                    count: Number.isFinite(count) ? count : 0,
                    originalIndex: index
                };
                if (item && typeof item === "object") {
                    Object.keys(item).forEach(function (key) {
                        if (key !== "name" && key !== "count") {
                            normalized[key] = item[key];
                        }
                    });
                }
                return normalized;
            })
            .filter(function (item) {
                return item.count > 0;
            })
            .sort(function (left, right) {
                if (right.count !== left.count) {
                    return right.count - left.count;
                }
                return left.originalIndex - right.originalIndex;
            })
            .slice(0, limit || 10);
    }

    function formatNumber(value) {
        var numericValue = Number(value || 0);
        try {
            return numericValue.toLocaleString("zh-CN");
        } catch (error) {
            return String(numericValue);
        }
    }

    function formatSpotCount(value) {
        return formatNumber(value) + " 个景点";
    }

    function formatChartValue(value, unit) {
        return formatNumber(value) + (unit ? " " + unit : "");
    }

    function truncateLabel(value, maxLength) {
        var label = String(value || "");
        if (label.length <= maxLength) {
            return label;
        }
        return label.slice(0, Math.max(1, maxLength - 2)) + "..";
    }

    function buildRankingTooltip(item, unit, template) {
        if (template === "hot") {
            return [
                "排名：" + (item.rank || ""),
                "景点：" + item.name,
                "地区：" + (item.region || "未标注地区"),
                "类别：" + (item.category || "未标注类别"),
                "平均评分：" + formatNumber(item.rating || 0),
                "热度分：" + formatNumber(item.hot_score || item.count || 0)
            ].join("\n");
        }
        return item.name + "：" + formatChartValue(item.count, unit || "个景点");
    }

    function getTooltip() {
        if (!chartTooltip) {
            chartTooltip = document.createElement("div");
            chartTooltip.className = "dashboard-chart-tooltip";
            chartTooltip.setAttribute("role", "tooltip");
            document.body.appendChild(chartTooltip);
        }
        return chartTooltip;
    }

    function moveTooltip(event, anchor) {
        var tooltip = getTooltip();
        var tooltipRect = tooltip.getBoundingClientRect();
        var x = 0;
        var y = 0;

        if (event && typeof event.clientX === "number" && typeof event.clientY === "number") {
            x = event.clientX + 14;
            y = event.clientY + 14;
        } else if (anchor) {
            var anchorRect = anchor.getBoundingClientRect();
            x = anchorRect.left + anchorRect.width / 2 + 10;
            y = anchorRect.top + anchorRect.height / 2 + 10;
        }

        if (x + tooltipRect.width + 12 > window.innerWidth) {
            x = Math.max(12, x - tooltipRect.width - 28);
        }
        if (y + tooltipRect.height + 12 > window.innerHeight) {
            y = Math.max(12, y - tooltipRect.height - 28);
        }

        tooltip.style.left = x + "px";
        tooltip.style.top = y + "px";
    }

    function showTooltip(text, event, anchor) {
        var tooltip = getTooltip();
        tooltip.textContent = text;
        tooltip.classList.add("is-visible");
        moveTooltip(event, anchor);
    }

    function hideTooltip() {
        if (chartTooltip) {
            chartTooltip.classList.remove("is-visible");
        }
    }

    function renderEmpty(root) {
        var empty = document.createElement("div");
        empty.className = "empty-state";
        empty.textContent = root.dataset.emptyText || "暂无统计数据。";
        root.appendChild(empty);
        root.classList.add("is-ready");
    }

    function startChartAnimation(root, callback) {
        if (reducedMotion) {
            root.classList.add("is-ready");
            callback();
            return;
        }
        window.requestAnimationFrame(function () {
            root.classList.add("is-ready");
            callback();
        });
    }

    function bindTooltipEvents(target, item, setActive, clearActive, anchor, tooltipText) {
        var text = tooltipText || item.name + "：" + formatSpotCount(item.count);
        target.addEventListener("mouseenter", function (event) {
            setActive();
            showTooltip(text, event, anchor || target);
        });
        target.addEventListener("mousemove", function (event) {
            showTooltip(text, event, anchor || target);
        });
        target.addEventListener("mouseleave", function () {
            clearActive();
            hideTooltip();
        });
        target.addEventListener("focus", function (event) {
            setActive();
            showTooltip(text, event, anchor || target);
        });
        target.addEventListener("blur", function () {
            clearActive();
            hideTooltip();
        });
    }

    function renderRankingChart(root) {
        var data = normalizeChartData(readChartData(root.dataset.chartSource), 10);
        root.innerHTML = "";
        root.classList.remove("is-ready");

        if (!data.length) {
            renderEmpty(root);
            return;
        }

        var maxCount = data[0].count || 1;
        var valueUnit = root.dataset.valueUnit || "个景点";
        var tooltipTemplate = root.dataset.tooltipTemplate || "";
        var maxNameLength = Number(root.dataset.nameLength || 8);
        var titleText = root.dataset.chartTitle || "排名统计 Top " + data.length;
        var measuredWidth = Math.round(root.getBoundingClientRect().width || root.clientWidth || 720);
        var width = Math.max(320, measuredWidth);
        var compact = width < 540;
        var rowHeight = compact ? 54 : 38;
        var topPadding = compact ? 18 : 24;
        var bottomPadding = compact ? 30 : 36;
        var leftPadding = compact ? 8 : 14;
        var rankWidth = compact ? 28 : 32;
        var labelX = leftPadding + rankWidth + 12;
        var barX = compact ? labelX : Math.min(214, Math.max(170, Math.round(width * 0.3)));
        var valueX = width - 10;
        var barRight = compact ? width - 10 : width - 126;
        var barWidth = Math.max(compact ? 180 : 220, barRight - barX);
        var height = topPadding + bottomPadding + data.length * rowHeight;
        var animatedBars = [];
        var rows = [];
        root.dataset.renderedWidth = String(width);

        var svg = createSvgElement("svg", "ranking-chart-svg");
        var titleId = "ranking-chart-title-" + Math.random().toString(36).slice(2);
        svg.setAttribute("viewBox", "0 0 " + width + " " + height);
        svg.setAttribute("role", "img");
        svg.setAttribute("aria-labelledby", titleId);

        var title = createSvgElement("title");
        title.setAttribute("id", titleId);
        title.textContent = titleText;
        svg.appendChild(title);

        var plotBg = createSvgElement("rect", "ranking-plot-bg");
        plotBg.setAttribute("x", barX);
            plotBg.setAttribute("y", topPadding - 12);
            plotBg.setAttribute("width", barWidth);
        plotBg.setAttribute("height", data.length * rowHeight + (compact ? 14 : 4));
        plotBg.setAttribute("rx", "10");
        svg.appendChild(plotBg);

        [0, 0.25, 0.5, 0.75, 1].forEach(function (tick) {
            var tickX = barX + barWidth * tick;
            var line = createSvgElement("line", "ranking-grid-line");
            line.setAttribute("x1", tickX);
            line.setAttribute("x2", tickX);
            line.setAttribute("y1", topPadding - 8);
            line.setAttribute("y2", topPadding + data.length * rowHeight + (compact ? 4 : -8));
            svg.appendChild(line);

            var tickLabel = createSvgElement("text", "ranking-axis-label");
            tickLabel.setAttribute("x", tickX);
            tickLabel.setAttribute("y", height - 10);
            tickLabel.textContent = formatNumber(Math.round(maxCount * tick));
            svg.appendChild(tickLabel);
        });

        data.forEach(function (item, index) {
            var rowY = topPadding + index * rowHeight;
            var labelY = compact ? rowY + 18 : rowY + 22;
            var barY = compact ? rowY + 30 : rowY + 10;
            var finalWidth = Math.max(10, item.count / maxCount * barWidth);
            var row = createSvgElement("g", "ranking-row");
            row.setAttribute("tabindex", "0");
            row.setAttribute("aria-label", buildRankingTooltip(item, valueUnit, tooltipTemplate).replace(/\n/g, "，"));

            var hitArea = createSvgElement("rect", "ranking-hit-area");
            hitArea.setAttribute("x", "0");
            hitArea.setAttribute("y", rowY - 2);
            hitArea.setAttribute("width", width);
            hitArea.setAttribute("height", rowHeight);
            row.appendChild(hitArea);

            var rankBadge = createSvgElement("rect", "ranking-rank-badge" + (index < 3 ? " is-top" : ""));
            rankBadge.setAttribute("x", leftPadding);
            rankBadge.setAttribute("y", compact ? rowY + 4 : rowY + 6);
            rankBadge.setAttribute("width", rankWidth);
            rankBadge.setAttribute("height", "24");
            rankBadge.setAttribute("rx", "12");
            row.appendChild(rankBadge);

            var rankText = createSvgElement("text", "ranking-rank-text");
            rankText.setAttribute("x", leftPadding + rankWidth / 2);
            rankText.setAttribute("y", compact ? rowY + 20 : rowY + 22);
            rankText.textContent = String(index + 1);
            row.appendChild(rankText);

            var label = createSvgElement("text", "ranking-label");
            label.setAttribute("x", labelX);
            label.setAttribute("y", labelY);
            label.textContent = truncateLabel(item.name, compact ? Math.max(10, maxNameLength) : maxNameLength);
            row.appendChild(label);

            var barTrack = createSvgElement("rect", "ranking-bar-track");
            barTrack.setAttribute("x", barX);
            barTrack.setAttribute("y", barY);
            barTrack.setAttribute("width", barWidth);
            barTrack.setAttribute("height", "16");
            barTrack.setAttribute("rx", "8");
            row.appendChild(barTrack);

            var bar = createSvgElement("rect", "ranking-bar-fill");
            bar.setAttribute("x", barX);
            bar.setAttribute("y", barY);
            bar.setAttribute("width", reducedMotion ? finalWidth : 0);
            bar.setAttribute("height", "16");
            bar.setAttribute("rx", "8");
            bar.setAttribute("fill", palette[Math.min(index, palette.length - 1)]);
            bar.style.transitionDelay = (index * 45) + "ms";
            row.appendChild(bar);
            animatedBars.push({ element: bar, width: finalWidth });

            var valueLabel = createSvgElement("text", "ranking-value");
            valueLabel.setAttribute("x", valueX);
            valueLabel.setAttribute("y", labelY);
            valueLabel.textContent = formatChartValue(item.count, valueUnit);
            row.appendChild(valueLabel);

            rows.push(row);
            bindTooltipEvents(row, item, function () {
                row.classList.add("is-active");
            }, function () {
                row.classList.remove("is-active");
            }, null, buildRankingTooltip(item, valueUnit, tooltipTemplate));

            svg.appendChild(row);
        });

        root.appendChild(svg);

        startChartAnimation(root, function () {
            animatedBars.forEach(function (bar) {
                bar.element.setAttribute("width", bar.width);
            });
        });
    }

    function renderColumnChart(root) {
        var data = normalizeChartData(readChartData(root.dataset.chartSource), 10);
        root.innerHTML = "";
        root.classList.remove("is-ready");

        if (!data.length) {
            renderEmpty(root);
            return;
        }

        var maxCount = data[0].count || 1;
        var valueUnit = root.dataset.valueUnit || "";
        var tooltipTemplate = root.dataset.tooltipTemplate || "";
        var maxNameLength = Number(root.dataset.nameLength || 6);
        var titleText = root.dataset.chartTitle || "柱状图 Top " + data.length;
        var measuredWidth = Math.round(root.getBoundingClientRect().width || root.clientWidth || 720);
        var width = Math.max(320, measuredWidth);
        var compact = width < 540;
        var height = compact ? 410 : 438;
        var topPadding = 32;
        var bottomPadding = compact ? 118 : 112;
        var leftPadding = compact ? 36 : 48;
        var rightPadding = compact ? 16 : 24;
        var plotWidth = width - leftPadding - rightPadding;
        var plotHeight = height - topPadding - bottomPadding;
        var baselineY = topPadding + plotHeight;
        var slotWidth = plotWidth / data.length;
        var barWidth = Math.max(14, Math.min(compact ? 26 : 42, slotWidth * 0.54));
        var animatedBars = [];
        root.dataset.renderedWidth = String(width);

        var svg = createSvgElement("svg", "column-chart-svg");
        var titleId = "column-chart-title-" + Math.random().toString(36).slice(2);
        svg.setAttribute("viewBox", "0 0 " + width + " " + height);
        svg.setAttribute("role", "img");
        svg.setAttribute("aria-labelledby", titleId);

        var title = createSvgElement("title");
        title.setAttribute("id", titleId);
        title.textContent = titleText;
        svg.appendChild(title);

        var plotBg = createSvgElement("rect", "column-plot-bg");
        plotBg.setAttribute("x", leftPadding);
        plotBg.setAttribute("y", topPadding - 12);
        plotBg.setAttribute("width", plotWidth);
        plotBg.setAttribute("height", plotHeight + 12);
        plotBg.setAttribute("rx", "12");
        svg.appendChild(plotBg);

        [0, 0.25, 0.5, 0.75, 1].forEach(function (tick) {
            var y = baselineY - plotHeight * tick;
            var line = createSvgElement("line", "column-grid-line");
            line.setAttribute("x1", leftPadding);
            line.setAttribute("x2", width - rightPadding);
            line.setAttribute("y1", y);
            line.setAttribute("y2", y);
            svg.appendChild(line);

            var tickLabel = createSvgElement("text", "column-axis-label");
            tickLabel.setAttribute("x", leftPadding - 9);
            tickLabel.setAttribute("y", y + 4);
            tickLabel.textContent = formatNumber(Math.round(maxCount * tick));
            svg.appendChild(tickLabel);
        });

        data.forEach(function (item, index) {
            var slotX = leftPadding + index * slotWidth;
            var barX = slotX + (slotWidth - barWidth) / 2;
            var finalHeight = Math.max(8, item.count / maxCount * plotHeight);
            var finalY = baselineY - finalHeight;
            var centerX = slotX + slotWidth / 2;
            var group = createSvgElement("g", "column-bar-group");
            group.setAttribute("tabindex", "0");
            group.setAttribute("aria-label", buildRankingTooltip(item, valueUnit, tooltipTemplate).replace(/\n/g, "，"));

            var hitArea = createSvgElement("rect", "column-hit-area");
            hitArea.setAttribute("x", slotX);
            hitArea.setAttribute("y", topPadding - 12);
            hitArea.setAttribute("width", slotWidth);
            hitArea.setAttribute("height", plotHeight + bottomPadding - 4);
            group.appendChild(hitArea);

            var bar = createSvgElement("rect", "column-bar-fill");
            bar.setAttribute("x", barX);
            bar.setAttribute("y", reducedMotion ? finalY : baselineY);
            bar.setAttribute("width", barWidth);
            bar.setAttribute("height", reducedMotion ? finalHeight : 0);
            bar.setAttribute("rx", Math.min(10, barWidth / 2));
            bar.setAttribute("fill", palette[Math.min(index, palette.length - 1)]);
            bar.style.transitionDelay = (index * 45) + "ms";
            group.appendChild(bar);
            animatedBars.push({ element: bar, y: finalY, height: finalHeight });

            var rankBadge = createSvgElement("text", "column-rank-label");
            rankBadge.setAttribute("x", centerX);
            rankBadge.setAttribute("y", baselineY + 21);
            rankBadge.textContent = "Top " + String(index + 1);
            group.appendChild(rankBadge);

            var nameLabel = createSvgElement("text", "column-name-label");
            nameLabel.setAttribute("x", centerX);
            nameLabel.setAttribute("y", baselineY + 42);
            nameLabel.textContent = truncateLabel(item.name, compact ? Math.max(4, maxNameLength - 1) : maxNameLength);
            group.appendChild(nameLabel);

            var valueLabel = createSvgElement("text", "column-value-label");
            valueLabel.setAttribute("x", centerX);
            valueLabel.setAttribute("y", finalY - 9);
            valueLabel.textContent = formatChartValue(item.count, valueUnit);
            group.appendChild(valueLabel);

            bindTooltipEvents(group, item, function () {
                group.classList.add("is-active");
            }, function () {
                group.classList.remove("is-active");
            }, null, buildRankingTooltip(item, valueUnit, tooltipTemplate));

            svg.appendChild(group);
        });

        root.appendChild(svg);

        startChartAnimation(root, function () {
            animatedBars.forEach(function (bar) {
                bar.element.setAttribute("y", bar.y);
                bar.element.setAttribute("height", bar.height);
            });
        });
    }

    function renderDonutChart(root) {
        var data = normalizeChartData(readChartData(root.dataset.chartSource), 10);
        root.innerHTML = "";
        root.classList.remove("is-ready");

        if (!data.length) {
            renderEmpty(root);
            return;
        }

        var total = data.reduce(function (sum, item) {
            return sum + item.count;
        }, 0);
        var radius = 72;
        var circumference = 2 * Math.PI * radius;
        var gap = data.length > 1 ? 3 : 0;
        var accumulatedLength = 0;
        var segments = [];
        var legendItems = [];

        var layout = document.createElement("div");
        layout.className = "donut-chart-layout";

        var visual = document.createElement("div");
        visual.className = "donut-visual";

        var svg = createSvgElement("svg", "donut-chart-svg");
        var titleId = "donut-chart-title-" + Math.random().toString(36).slice(2);
        svg.setAttribute("viewBox", "0 0 240 240");
        svg.setAttribute("role", "img");
        svg.setAttribute("aria-labelledby", titleId);

        var title = createSvgElement("title");
        title.setAttribute("id", titleId);
        title.textContent = "各类别景点数量统计 Top " + data.length;
        svg.appendChild(title);

        var baseCircle = createSvgElement("circle", "donut-base");
        baseCircle.setAttribute("cx", "120");
        baseCircle.setAttribute("cy", "120");
        baseCircle.setAttribute("r", radius);
        svg.appendChild(baseCircle);

        data.forEach(function (item, index) {
            var rawLength = item.count / total * circumference;
            var visibleLength = Math.max(0, rawLength - gap);
            var targetDash = visibleLength + " " + (circumference - visibleLength);
            var segment = createSvgElement("circle", "donut-segment");
            segment.setAttribute("cx", "120");
            segment.setAttribute("cy", "120");
            segment.setAttribute("r", radius);
            segment.setAttribute("stroke", palette[index % palette.length]);
            segment.setAttribute("stroke-dasharray", reducedMotion ? targetDash : "0 " + circumference);
            segment.setAttribute("stroke-dashoffset", -accumulatedLength);
            segment.setAttribute("transform", "rotate(-90 120 120)");
            segment.setAttribute("tabindex", "0");
            segment.setAttribute("aria-label", item.name + "：" + formatSpotCount(item.count));
            segment.style.transitionDelay = (80 + index * 55) + "ms";
            svg.appendChild(segment);
            segments.push({ element: segment, dash: targetDash, item: item });
            accumulatedLength += rawLength;
        });

        var centerLabel = createSvgElement("text", "donut-center-label");
        centerLabel.setAttribute("x", "120");
        centerLabel.setAttribute("y", "104");
        centerLabel.textContent = "合计";
        svg.appendChild(centerLabel);

        var centerValue = createSvgElement("text", "donut-center-value");
        centerValue.setAttribute("x", "120");
        centerValue.setAttribute("y", "132");
        centerValue.textContent = formatNumber(total);
        svg.appendChild(centerValue);

        var centerUnit = createSvgElement("text", "donut-center-unit");
        centerUnit.setAttribute("x", "120");
        centerUnit.setAttribute("y", "154");
        centerUnit.textContent = "个景点";
        svg.appendChild(centerUnit);

        visual.appendChild(svg);
        layout.appendChild(visual);

        var legend = document.createElement("div");
        legend.className = "donut-legend";

        function setActive(index) {
            segments.forEach(function (segment, segmentIndex) {
                segment.element.classList.toggle("is-active", segmentIndex === index);
                segment.element.classList.toggle("is-dimmed", index !== null && segmentIndex !== index);
            });
            legendItems.forEach(function (legendItem, legendIndex) {
                legendItem.classList.toggle("is-active", legendIndex === index);
            });
        }

        function clearActive() {
            setActive(null);
        }

        data.forEach(function (item, index) {
            var percent = total ? Math.round(item.count / total * 100) : 0;
            var legendButton = document.createElement("button");
            legendButton.type = "button";
            legendButton.className = "donut-legend-item";
            legendButton.setAttribute("aria-label", item.name + "：" + formatSpotCount(item.count));

            var swatch = document.createElement("span");
            swatch.className = "donut-legend-swatch";
            swatch.style.background = palette[index % palette.length];

            var label = document.createElement("span");
            label.className = "donut-legend-name";
            label.textContent = item.name;

            var count = document.createElement("strong");
            count.className = "donut-legend-count";
            count.textContent = formatSpotCount(item.count);

            var ratio = document.createElement("span");
            ratio.className = "donut-legend-ratio";
            ratio.textContent = percent + "%";

            legendButton.appendChild(swatch);
            legendButton.appendChild(label);
            legendButton.appendChild(count);
            legendButton.appendChild(ratio);
            legend.appendChild(legendButton);
            legendItems.push(legendButton);

            bindTooltipEvents(legendButton, item, function () {
                setActive(index);
            }, clearActive, legendButton);
        });

        segments.forEach(function (segment, index) {
            bindTooltipEvents(segment.element, segment.item, function () {
                setActive(index);
            }, clearActive, root);
        });

        layout.appendChild(legend);
        root.appendChild(layout);

        startChartAnimation(root, function () {
            segments.forEach(function (segment) {
                segment.element.setAttribute("stroke-dasharray", segment.dash);
            });
        });
    }

    function bindResponsiveChart(root, renderChart) {
        renderChart(root);

        if (window.ResizeObserver) {
            var resizeTimer = null;
            var observer = new ResizeObserver(function (entries) {
                var entry = entries && entries[0];
                var nextWidth = entry ? Math.round(entry.contentRect.width) : 0;
                if (Math.abs(nextWidth - Number(root.dataset.renderedWidth || 0)) < 18) {
                    return;
                }
                window.clearTimeout(resizeTimer);
                resizeTimer = window.setTimeout(function () {
                    renderChart(root);
                }, 140);
            });
            observer.observe(root);
        } else {
            window.addEventListener("resize", function () {
                window.clearTimeout(root._chartResizeTimer);
                root._chartResizeTimer = window.setTimeout(function () {
                    renderChart(root);
                }, 160);
            });
        }
    }

    onReady(function () {
        document.querySelectorAll("[data-ranking-chart]").forEach(function (root) {
            bindResponsiveChart(root, renderRankingChart);
        });
        document.querySelectorAll("[data-column-chart]").forEach(function (root) {
            bindResponsiveChart(root, renderColumnChart);
        });
        document.querySelectorAll("[data-donut-chart]").forEach(renderDonutChart);
    });
})();
