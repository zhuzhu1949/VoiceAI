"""Transient editable confirmation only for ambiguous utterances."""
import sys,json,tkinter as tk
def main():
    data=json.load(sys.stdin)
    win=tk.Tk()
    win.title('核对语音')
    win.attributes('-topmost',True)
    win.configure(bg='#12263a',padx=18,pady=14)
    win.resizable(False,False)
    def label(text,color):
        tk.Label(win,text=text,font=('Microsoft YaHei UI',10),fg=color,bg='#12263a',
            wraplength=470,justify='left').pack(anchor='w',pady=(0,8))
    label(data['note'],'#ffd79c')
    label('识别原文  '+data['raw'][:112],'#b4c8db')
    edit=tk.Text(win,width=46,height=4,wrap='char',relief='flat',padx=10,pady=8,
                 font=('Microsoft YaHei UI',11),undo=True)
    edit.insert('1.0',data['text'])
    edit.pack(fill='x')
    labels={'ChatGPT':'ChatGPT · 当前桌面对话','WorkBuddy':'WorkBuddy','Codex':'Codex · 独立只读问答'}
    dest=tk.StringVar(win,value=labels[data['agent']])
    options=tk.OptionMenu(win,dest,*labels.values())
    options.pack(anchor='w',pady=(8,0))
    row=tk.Frame(win,bg='#12263a')
    row.pack(fill='x',pady=(12,0))
    def done(action):
        value=edit.get('1.0','end-1c').strip().replace('\n',' ')
        if value and action:print(json.dumps(dict(action=action,text=value,target=next(k for k,v in labels.items() if v==dest.get()))),flush=True)
        win.destroy()
    for name,key in [('取消',''),('仅复制','copy'),('确认转达','send')]:
        tk.Button(row,text=name,command=lambda x=key:done(x),bg='#7de3cc' if key=='send' else '#dce5f0',
                  relief='flat',padx=12,pady=4).pack(side='right',padx=4)
    win.bind('<Escape>',lambda e:done(''))
    win.bind('<Control-Return>',lambda e:done('send'))
    win.update_idletasks()
    win.geometry('+%s+%s'%(max(0,win.winfo_screenwidth()-win.winfo_width()-48),
                             max(0,win.winfo_screenheight()-win.winfo_height()-210)))
    edit.focus_set()
    win.after(75000,win.destroy)
    win.mainloop()
if __name__=='__main__':main()
