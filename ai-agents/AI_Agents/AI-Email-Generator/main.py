import gradio as gr
from app.email_asistant import generate_email

demo = gr.Interface(
             fn = generate_email,
             inputs = [
               gr.Dropdown(
                     choices=[
                   "Proffesional",
                   "Sales",
                   "Support",
                   "Interview",
                   "Follow-up",
                   "Meeting Request",

               ],
               label="Email Type",
               value="Proffesional"
               ),
               gr.Dropdown(
                          choices=[
                              "Professional",
                              "Friendly",
                              "Formal",
                              "Confident",
                              "Persuasive",
                          ],

                          label="Tone",

                          value="Professional",
                      ),



             gr.Textbox(
                        label="Purpose of the Email",

                        placeholder=(
                            "Example: Request feedback "
                            "after technical interview."
                        ),

                        lines=4,
                    ),

                    gr.Textbox(
                        label="Additional Context",

                        placeholder=(
                            "Example: Mention that "
                            "I enjoyed learning about the team."
                        ),

                        lines=4,
                    ),
                ],

                outputs=gr.Markdown(
                    label="Generated Email"
                ),

                title="AI Email Generator",

                description=(
                    "Generate professional emails using AI."
                ),
)


if __name__ == "__main__":
    demo.launch()
