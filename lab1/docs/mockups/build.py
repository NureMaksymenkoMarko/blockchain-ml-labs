from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
p=Path(__file__).parent
nav=['Огляд','Каталог API','Гаманець','Квитанції','Доходи']
def screen(i,title,subtitle,blocks):
    fig,ax=plt.subplots(figsize=(10,5.8));ax.set(xlim=(0,100),ylim=(0,58));ax.axis('off')
    ax.add_patch(Rectangle((0,0),100,58,color='#f3f6f7'))
    ax.add_patch(Rectangle((0,0),21,58,color='#173d47'))
    ax.text(4,53,'MLPay',fontsize=19,weight='bold',color='white')
    for j,n in enumerate(nav):
        y=45-j*7
        if i==j:ax.add_patch(FancyBboxPatch((2,y-2),17,5,boxstyle='round,pad=.2',facecolor='#306778',edgecolor='none'))
        ax.text(4,y,n,color='white',va='center',fontsize=10)
    ax.text(25,53,title,fontsize=19,weight='bold',color='#1c3943');ax.text(25,49,subtitle,fontsize=10,color='#59747b')
    ax.text(97,54,'Sepolia • макет',ha='right',fontsize=9,color='#526b77')
    for x,y,w,h,heading,lines,button in blocks:
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=.4,rounding_size=1',facecolor='white',edgecolor='#d2dfe3'))
        ax.text(x+2,y+h-4,heading,weight='bold',fontsize=11,color='#173d47')
        for k,line in enumerate(lines):ax.text(x+2,y+h-8-k*3.8,line,fontsize=9.5,color='#374d54')
        if button:
            ax.add_patch(FancyBboxPatch((x+2,y+1.8),w-4,4,boxstyle='round,pad=.2',facecolor='#267966',edgecolor='none'));ax.text(x+w/2,y+3.8,button,ha='center',va='center',color='white',fontsize=9)
    fig.savefig(p/f'{i+1:02d}.png',dpi=150,bbox_inches='tight',pad_inches=.02);plt.close(fig)
screen(0,'Огляд клієнта','Баланс, тариф і повідомлення',[(26,27,32,17,'Баланс',['0,025 test ETH','Доступно: 0,020'],'Поповнити'),(62,27,32,17,'Тариф',['0,000001 ETH / виклик','Наступна година: +5%'],None),(26,6,68,17,'Повідомлення',['Тариф зміниться з 14:00 UTC','Лояльність: знижка 10%','Остання квитанція: підтверджена'],'Переглянути квитанції')])
screen(1,'Каталог API','Виберіть модель і підтвердіть максимальну суму',[(26,26,32,19,'Text inference',['Вхід: текст','Тариф: 0,000001 ETH','Одиниць: 1'],'Викликати'),(62,26,32,19,'Vision inference',['Вхід: зображення','Тариф: 0,000001 ETH','Одиниць: 1'],'Викликати'),(26,6,68,16,'Підтвердження',['Хеш результату: 0x8a…','Максимальна сума: 0,0000009 ETH'],'Підписати квитанцію')])
screen(2,'Гаманець','Поповнення та відкладене виведення',[(26,25,68,20,'Поповнення',['Адреса: 0xA1…c9','Сума: 0,01 test ETH','Мережа: Sepolia'],'Підтвердити у гаманці'),(26,6,68,15,'Виведення',['Заявка блокує нові виклики на 2 години','Сума: 0,005 test ETH'],'Запросити виведення')])
screen(3,'Квитанції','Пакетні списання та перевірка статусу',[(26,6,68,39,'Історія',['ID          Модель       Сума              Стан','R001      Text            0,0000009      Settled','R002      Vision         0,0000010      Submitted','R003      Text            0,0000010      Signed','','TX: 0xC9…20 • підтверджено','Повторне ID: відхиляється'],'Відкрити деталі')])
screen(4,'Доходи постачальника','Частки доходу та виведення',[(26,26,32,19,'Моя частка',['Постачальник A: 70%','Доступно: 0,014 ETH'],'Отримати'),(62,26,32,19,'Мережа',['Постачальник B: 20%','Платформа: 10%'],None),(26,6,68,16,'Останній розподіл',['Пакет: 20 квитанцій','Сума розподілу: 0,000019 ETH'],'Історія подій')])
