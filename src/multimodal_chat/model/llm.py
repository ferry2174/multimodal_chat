from modelscope import AutoModelForCausalLM, AutoTokenizer


# llm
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

