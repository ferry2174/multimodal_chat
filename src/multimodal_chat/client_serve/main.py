import json
import os
import textwrap

import gradio as gr
import numpy as np
from modelscope import AutoModelForCausalLM, AutoTokenizer
from openai import OpenAI
from sentence_transformers import SentenceTransformer


# llm
#model_name = "qwen/Qwen2.5-14B-Instruct-AWQ"
#model_name = "qwen/Qwen2.5-7B-Instruct-GPTQ-Int8"
model_name = "qwen/Qwen2.5-3B-Instruct-GPTQ-Int8"
model_llm = AutoModelForCausalLM.from_pretrained(model_name, torch_dtype="auto", device_map="auto")
tokenizer_llm = AutoTokenizer.from_pretrained(model_name)
def generate(prompt):
    text = tokenizer_llm.apply_chat_template(prompt, tokenize=False, add_generation_prompt=True)
    model_inputs = tokenizer_llm([text], return_tensors="pt").to(model_llm.device)
    generated_ids = model_llm.generate(**model_inputs, max_new_tokens=512)
    generated_ids = [
        output_ids[len(input_ids) :] for input_ids, output_ids in zip(model_inputs.input_ids, generated_ids)
    ]
    return tokenizer_llm.batch_decode(generated_ids, skip_special_tokens=True)[0]

#client = OpenAI(api_key="sk-233a5931660b4d06b0725e6ca7836495", base_url="https://api.deepseek.com/v1")
#def generate(prompt):
#    """
#    use deepseek
#    """
#    response = client.chat.completions.create(
#        model="deepseek-chat",
#        messages=prompt,
#        max_tokens=1024,
#        temperature=0.7,
#        stream=False
#    )
#    return response.choices[0].message.content

abs_dir = os.path.dirname(os.path.abspath(__file__))
model = SentenceTransformer("Alibaba-NLP/gte-base-en-v1.5", trust_remote_code=True)
json_file_path = os.path.join(abs_dir, "conversations.json")
with open(json_file_path, 'r', encoding='utf-8') as json_file:
    dialogues = json.load(json_file)
docs_embed = model.encode(dialogues, normalize_embeddings=True)
print(docs_embed.shape)

products_file_path = os.path.join(abs_dir, "products.txt")
with open(products_file_path, 'r', encoding='utf-8') as products_file:
    PRODUCTS = products_file.read()

def respond(message, chat_history):
    query_embed = model.encode(message, normalize_embeddings=True)
    similarities = np.dot(docs_embed, query_embed.T)
    top_3_idx = np.argsort(similarities, axis=0)[-3:][::-1].tolist()
    print(top_3_idx)
    most_similar_documents = [dialogues[idx] for idx in top_3_idx]
    CONTEXT = ""
    for i, p in enumerate(most_similar_documents):
        wrapped_text = textwrap.fill(str(p), width=100)
        print("-----------------------------------------------------------------")
        print(wrapped_text)
        print("-----------------------------------------------------------------")
        CONTEXT += wrapped_text + "\n\n"
    prompt = f"""
    PRODUCTS includes various types of products from small loan companies, as well as targeted customers;
    When the user has corresponding requirements, you can choose the product that is most similar to the customer's needs and recommend it to them, and explain the characteristics of the recommended product to them.
    The CONTEXT contains records of past conversations between customer agents and customers.
    Its structure is as follows: block with 'role': 'customer' are customer's questions, and block with 'role': 'agent' are agent's answers. Usually, there is a customer first, followed by the agent's response. What you need to imitate is the agent's response.
    Customers may inquire about some small loan products, or they may have already applied for small loans and encountered problems during use.
    If customers want to learn about small loan products, recommend suitable products for them.  And introduce them to the features of the product you recommend.
    CONVERSATION stores the recent conversations between the agent and the customer.
    You need to refer to these conversations to continue the conversation with the customer and help them solve problems.
    If you don't know the answer, just say that you don't know, don't try to make up an answer.
    --------------------------
    PRODUCTS:{PRODUCTS}
    --------------------------
    CONTEXT: {CONTEXT}
    --------------------------
    CONVERSATION:{chat_history}
    """
    prompt = [{"role": "system", "content": prompt}, {"role": "user", "content": message}]
    chat_history.append({"role": "assistant", "content": generate(prompt)})
    return "", chat_history

def user_submit(message, chat_history):
    chat_history.append({"role": "user", "content": message})
    return "", chat_history

with gr.Blocks() as demo:
    chatbot = gr.Chatbot(type="messages", height="70vh")
    msg = gr.Textbox(show_label=False, placeholder="请输入您的消息...")
    clear = gr.ClearButton([msg, chatbot])

    msg.submit(user_submit, [msg, chatbot], [msg, chatbot]).then(respond, [msg, chatbot], [msg, chatbot])

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=8000)
