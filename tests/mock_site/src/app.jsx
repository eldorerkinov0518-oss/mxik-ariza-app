// Test double of the tasnif.soliq.uz «Отправить заявку» form.
// Field names, components and behaviour follow the real page (antd 4 Form, Select, Upload,
// masked phone, barcode lookup, captcha, submit handler), so the filler is exercised
// against the same DOM structure it meets on the real site.
import React, { useEffect, useState } from "react";
import ReactDOM from "react-dom";
import { Button, Checkbox, Col, Form, Input, Modal, Row, Select, Upload, message } from "antd";
import { IMaskInput } from "react-imask";
import "antd/dist/antd.css";

const API = "/api/cls-api";
const getJson = (url) => fetch(API + url).then((r) => r.json());
const REQUIRED = [{ required: true, message: "Илтимос маълумотларни киритинг" }];

function useList(id, enabled) {
  const [data, setData] = useState([]);
  useEffect(() => {
    setData([]);
    if (enabled) getJson(`/category/list?category_id=${id}&lang=ru`).then((d) => setData(d.data || []));
  }, [id, enabled]);
  return data.map((i) => ({ key: i.code, label: i.name, value: i.code }));
}

const Phone = ({ value, onChange, id }) => (
  <IMaskInput id={id} className="ant-input" mask="+998 (00) 000 00 00" value={value || ""}
    onAccept={(v) => onChange && onChange(v)} />
);

// Like the real barcode box: reports the value itself (not an event) and ignores the injected id.
const Barcode = ({ value, onChange }) => (
  <input className="ant-input" maxLength={20} value={value || ""}
    onChange={(e) => onChange(e.target.value.replace(/\D/g, ""))} />
);

function Captcha({ onGuid }) {
  const [c, setC] = useState({});
  const load = () => getJson("/captcha/get").then((d) => { setC(d.data); onGuid(d.data.guid); });
  useEffect(() => { load(); }, []);
  return <div><img alt="captcha" src={c.image} width={120} height={40} /><button type="button" onClick={load}>↻</button></div>;
}

function beforeUpload(file) {
  const okType = file.type === "image/jpeg" || file.type === "image/png";
  if (!okType) { message.error("You can only upload JPG/PNG file!"); return Upload.LIST_IGNORE; }
  if (!(file.size / 1024 / 1024 < 2)) { message.error("Image must smaller than 2MB!"); return Upload.LIST_IGNORE; }
  return true;
}

function ApplicationModal({ visible, setVisible }) {
  const [form] = Form.useForm();
  const [vals, setVals] = useState({});
  const [guid, setGuid] = useState(null);
  const [barcode, setBarcode] = useState("");
  const [existing, setExisting] = useState(false);
  const [units, setUnits] = useState([]);
  const groups = useList(0, visible);
  const classes = useList(vals.category_id || 0, !!vals.category_id);
  const subs = useList(vals.class || 0, !!vals.class);
  const positions = useList(vals.subClass || 0, !!vals.subClass);

  useEffect(() => {
    getJson("/integration-mxik/references/get/units/all?pageNo=0&pageSize=1000")
      .then((d) => setUnits((d.data || []).map((u) => ({ key: u.id, label: u.name, value: u.id }))));
  }, []);
  useEffect(() => {
    if (!barcode) { setExisting(false); return undefined; }
    const t = setTimeout(() => {
      getJson(`/mxik/search/by-params?gtin=${barcode}`).then((d) => {
        const first = d && d.data && d.data.content && d.data.content[0];
        setExisting(first ? first.mxikCode : false);
      });
    }, 500);
    return () => clearTimeout(t);
  }, [barcode]);

  const onFinish = (v) => {
    const body = {
      phone: v.phone, category_id: v.position, productName: v.productName, productBrand: v.productBrand,
      productModel: v.productModel, productInfo: v.productInfo, tnved: v.tnved && v.tnved.toString(),
      internationalCode: v.internationalCode && v.internationalCode.toString(),
      unit_id: v.unit_id && parseInt(v.unit_id, 10), packagingName: v.packagingName,
      fileGuid: v.fileGuid && v.fileGuid[0].response,
    };
    const q = `?lang=ru&captcha=${encodeURIComponent(v.captcha)}&guid=${guid}`;
    fetch(API + "/user-products/add-product" + q, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
    }).then(async (r) => {
      if (!r.ok) {
        const d = await r.json().catch(() => ({}));
        if (d.error === "Incorrect captcha code!") message.error("Символы в рисунках не правильно");
        else message.error("Хатолик юз берди");
        return;
      }
      setVals({}); setBarcode(""); form.resetFields(); message.success("Информация успешно отправляет");
    });
  };

  const goods = vals.category_id !== 2 && vals.category_id !== 3;
  return (
    <Modal centered title="Отправить заявку" visible={visible} footer={null} width={900}
      onCancel={() => setVisible(false)}>
      <Form form={form} layout="vertical" onFinish={onFinish}
        onFinishFailed={(e) => message.error(`Хатолик юз берди ${e.errorFields[0].errors}`)}
        onValuesChange={(_, all) => setVals(all)}>
        <Row gutter={20}>
          <Col md={12} xs={24}><Form.Item label="Телефонный номер" name="phone" rules={REQUIRED}><Phone /></Form.Item></Col>
          <Col md={12} xs={24}><Form.Item label="Группа" name="category_id" rules={REQUIRED}>
            <Select allowClear size="large" placeholder="Выберите" options={groups}
              onSelect={() => form.resetFields(["class", "subClass", "position"])} /></Form.Item></Col>
          <Col md={12} xs={24}><Form.Item label="Класс" name="class" rules={REQUIRED}>
            <Select size="large" placeholder="Выберите" disabled={!vals.category_id} options={classes}
              onSelect={() => form.resetFields(["subClass", "position"])} /></Form.Item></Col>
          <Col md={12} xs={24}><Form.Item label="Подкласс" name="subClass" rules={REQUIRED}>
            <Select allowClear size="large" placeholder="Выберите" disabled={!vals.class} options={subs}
              onSelect={() => form.resetFields(["position"])} /></Form.Item></Col>
          <Col md={12} xs={24}><Form.Item label="Позиция" name="position" rules={REQUIRED}>
            <Select allowClear size="large" placeholder="Выберите" disabled={!vals.subClass} options={positions} /></Form.Item></Col>
          <Col md={12} xs={24}><Form.Item label="Название товара" name="productName" rules={REQUIRED}><Input /></Form.Item></Col>
          {goods && <>
            <Col md={12} xs={24}><Form.Item label="Бренд" name="productBrand"><Input /></Form.Item></Col>
            <Col md={12} xs={24}><Form.Item label="Модель" name="productModel"><Input /></Form.Item></Col>
          </>}
          <Col md={24} xs={24}><Form.Item label="Описание товара" name="productInfo" rules={REQUIRED}>
            <Input.TextArea maxLength={1000} /></Form.Item></Col>
          {goods && <>
            <Col md={12} xs={24}><Form.Item label="Код ТНВЭД" name="tnved" rules={REQUIRED}>
              <Input maxLength={10} inputMode="numeric"
                onChange={(e) => form.setFieldsValue({ tnved: e.target.value.replace(/\D/g, "") })} /></Form.Item></Col>
            <Col md={12} xs={24}><Form.Item label="Штрих код" name="internationalCode"
              validateStatus={existing ? "error" : ""} help={existing ? `${existing} MXIK код яратилган` : null}>
              <Barcode onChange={(v) => { form.setFieldsValue({ internationalCode: v }); setBarcode(v); }} /></Form.Item></Col>
          </>}
          <Col md={12} xs={24}><Form.Item label="Единица имерения" name="unit_id">
            <Select allowClear size="large" placeholder="Выберите" options={units} /></Form.Item></Col>
          {goods && <Col md={12} xs={24}><Form.Item label="Упаковка товара" name="packagingName"><Input /></Form.Item></Col>}
          <Col md={12} xs={24}><div style={{ display: "flex", gap: 20 }}>
            <Captcha onGuid={setGuid} />
            <Form.Item name="captcha" rules={REQUIRED} style={{ width: "100%" }}>
              <Input placeholder="Напишите символ из рисунка" /></Form.Item></div></Col>
          <Col span={24}><Form.Item name="exemption" valuePropName="checked"><Checkbox>Льгота</Checkbox></Form.Item></Col>
          {vals.category_id === 1 && <Col md={24} xs={24}>
            <Form.Item name="fileGuid" valuePropName="fileList" noStyle
              getValueFromEvent={(e) => (Array.isArray(e) ? e : e && e.fileList)}
              rules={[{ required: true, message: "Пожалуйста загрузите фото" }]}>
              <Upload beforeUpload={beforeUpload} action={API + "/file/upload"} listType="picture" multiple
                accept="image/png, image/gif, image/jpeg, image/jpg"
                headers={{ Authorization: "Bearer " + localStorage.getItem("token") }}
                data={(f) => ({ content_type: f.type, file_size: f.size, original_filename: f.name })}>
                <Button size="large">Загрузить фото <span style={{ fontSize: 10, paddingLeft: 5 }}>(10 mb)</span></Button>
              </Upload></Form.Item></Col>}
          <Col md={24} xs={24}><div>
            <Button type="text" size="large" shape="round" onClick={() => setVisible(false)}>Отменить</Button>
            <Button type="primary" size="large" shape="round" htmlType="submit">Отправить</Button></div></Col>
        </Row>
      </Form>
    </Modal>
  );
}

function App() {
  const [visible, setVisible] = useState(false);
  if (location.pathname === "/sign-in") return <h1 id="sign-in">Тизимга кириш</h1>;
  const open = () => {
    setVisible(true);
    if (!localStorage.getItem("token") || localStorage.getItem("token") === "expired") {
      message.info("Рўйхатдан ўтинг илтимос!");
      setTimeout(() => { location.href = "/sign-in"; }, 300);
    }
  };
  return (
    <div style={{ padding: 40 }}>
      <h1>МАҲСУЛОТЛАР ЯГОНА ЭЛЕКТРОН МИЛЛИЙ КАТАЛОГИ</h1>
      <p className="hover:text-blue-default cursor-pointer duration-200 underline" onClick={open}>
        Янги МХИК яратиш ёки ўлчов бирлигини қўшиш бўйича сўровнома юбориш</p>
      <ApplicationModal visible={visible} setVisible={setVisible} />
    </div>
  );
}

ReactDOM.render(<App />, document.getElementById("root"));
