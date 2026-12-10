import { fireEvent, render, screen } from "@testing-library/react";
import { HypothesisList } from "./HypothesisList";

test("evidence chip invokes timeline link", () => {
  let selected = "";
  render(<HypothesisList onChip={(id)=>selected=id} items={[{cause:"OOM",confidence:.9,evidence_ids:["E1"],reasoning:"memory",suggested_action:"restart"}]} />);
  fireEvent.click(screen.getByRole("button",{name:"Show evidence E1"}));
  expect(selected).toBe("E1");
});
