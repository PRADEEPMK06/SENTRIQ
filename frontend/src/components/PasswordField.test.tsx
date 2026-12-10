import { fireEvent, render, screen } from "@testing-library/react";
import { PasswordField } from "./PasswordField";

test("lets the user reveal and hide only the password entered in the form", () => {
  render(<PasswordField label="Password" value="my-local-password" onChange={() => {}} />);

  const input = screen.getByLabelText("Password");
  expect(input).toHaveAttribute("type", "password");

  fireEvent.click(screen.getByRole("button", { name: "Show password" }));
  expect(input).toHaveAttribute("type", "text");
  expect(screen.getByDisplayValue("my-local-password")).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Hide password" }));
  expect(input).toHaveAttribute("type", "password");
});
