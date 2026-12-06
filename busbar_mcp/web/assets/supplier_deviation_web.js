const traceButton = document.querySelector("#trace");
const applyButton = document.querySelector("#apply");
const statusMessage = document.querySelector("#status");
const intake = document.querySelector("#intake");
const review = document.querySelector("#review");
const impact = document.querySelector("#impact");

const labels = {
  conforms: "Conforms",
  rework_required: "Rework required",
  pending: "Pending inspection",
  cleared: "Cleared",
  rework: "Rework",
  hold: "Hold",
  eligible_for_delivery_review: "Eligible for delivery review",
  at_risk_pending_inspection: "At risk · inspection pending",
  conditional_on_rework_and_reinspection: "Conditional · rework and reinspection",
  at_risk_rework_after_delivery_date: "At risk · rework after delivery date",
};

function fillRows(selector, rows) {
  const tableRows = rows.map(values => {
    const row = document.createElement("tr");
    for (const value of values) {
      const cell = document.createElement("td");
      cell.textContent = value;
      row.append(cell);
    }
    return row;
  });
  document.querySelector(selector).replaceChildren(...tableRows);
}

async function loadReport(path, loading, onSuccess) {
  traceButton.disabled = applyButton.disabled = true;
  statusMessage.textContent = loading;
  try {
    const response = await fetch(path);
    const report = await response.json();
    if (!response.ok) throw new Error(report.error || "The demo could not complete.");
    onSuccess(report);
  } catch (error) {
    statusMessage.textContent = error.message;
  } finally {
    traceButton.disabled = applyButton.disabled = false;
  }
}

traceButton.addEventListener("click", () => {
  intake.hidden = review.hidden = impact.hidden = true;
  return loadReport("/api/supplier-deviation", "Loading the deviation and tracing affected serial numbers…", report => {
    const trace = report.intake.evidence;
    const engineering = report.engineering.evidence;
    document.querySelector("#notice").textContent = trace.notice;
    document.querySelector("#trace-summary").textContent =
      `${trace.case_id} · Lot ${trace.lot_id} · Busbar ${trace.part_number} Rev ${trace.busbar_revision} · ${trace.serials.length} affected racks`;
    fillRows("#trace-rows", engineering.units.map(unit => [unit.serial, labels[unit.inspection]]));
    document.querySelector("#process-summary").textContent =
      `Rack Rev ${engineering.rack_revision} uses connector ${engineering.connector_part_number}. Approved forming process ${engineering.approved_process}. Reported process ${engineering.reported_process}.`;
    intake.hidden = review.hidden = false;
    statusMessage.textContent = "Awaiting engineering and quality disposition.";
  });
});

applyButton.addEventListener("click", () => {
  impact.hidden = true;
  return loadReport("/api/supplier-deviation/impact", "Evaluating delivery impact…", report => {
    const evidence = report.supply_chain.evidence;
    const {cleared, rework, hold} = evidence.counts;
    const atRisk = evidence.units.filter(unit => unit.delivery_status.startsWith("at_risk_")).length;
    document.querySelector("#impact-summary").textContent =
      `Sample disposition as of ${evidence.as_of}. ${cleared} cleared for delivery review, ${rework} for rework, and ${hold} held. ${atRisk} deliveries at risk.`;
    fillRows("#impact-rows", evidence.units.map(unit => [
      unit.serial, labels[unit.disposition], unit.scheduled_delivery,
      unit.estimated_rework_complete || "—", labels[unit.delivery_status],
    ]));
    impact.hidden = false;
    statusMessage.textContent = "Delivery impact assessed using the sample disposition.";
    impact.scrollIntoView({block: "start"});
  });
});
