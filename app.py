import streamlit as st
from groq import Groq

st.title("My Free AI Tool")

client = Groq(api_key=st.secrets["GROQ_API_KEY"])

user_text = st.text_area("Ask my AI anything:", height=150)

if st.button("Generate Answer"):
    if user_text.strip():
        with st.spinner("Thinking..."):
            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": user_text}]
            )
            st.write(response.choices[0].message.content)
    else:
        st.warning("Please type something first!")
